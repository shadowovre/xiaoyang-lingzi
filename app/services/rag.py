"""RAG 检索增强：文档切块 -> 本地向量化 -> 余弦相似度检索（向量存于 SQLite）。

设计说明：
- 不依赖外部 Embedding 服务与重型向量库，使用「字符 n-gram 哈希向量 + TF 权重」，
  在几百个知识块规模下召回效果稳定，且离线可用；
- 表结构（knowledge_chunks）与向量字段解耦，后续可无缝替换为云端 Embedding / Chroma。
"""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter

from sqlmodel import Session, delete, select

from app.core.config import KNOWLEDGE_DIR
from app.models import KnowledgeChunk

DIM = 384
_CN_RE = re.compile(r"[\u4e00-\u9fff]+")
_WORD_RE = re.compile(r"[a-zA-Z0-9]+")


def _tokens(text: str) -> list[str]:
    text = text.lower()
    tokens: list[str] = []
    for seg in _CN_RE.findall(text):
        tokens.extend(seg)  # 单字
        tokens.extend(seg[i : i + 2] for i in range(len(seg) - 1))  # 二元组
    tokens.extend(_WORD_RE.findall(text))
    return tokens


def embed_text(text: str) -> list[float]:
    """哈希技巧把 token 映射到固定维度，带正负号减少冲突，最后 L2 归一化。"""
    vec = [0.0] * DIM
    counts = Counter(_tokens(text))
    for tok, cnt in counts.items():
        h = int(hashlib.md5(tok.encode("utf-8")).hexdigest(), 16)
        idx = h % DIM
        sign = 1.0 if (h >> 16) & 1 else -1.0
        vec[idx] += sign * (1.0 + math.log(cnt))
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 5) for v in vec]


def cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def chunk_markdown(text: str, size: int = 420, overlap: int = 60) -> list[str]:
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    chunks: list[str] = []
    buf = ""
    for p in paras:
        if len(buf) + len(p) + 1 <= size:
            buf = f"{buf}\n{p}".strip()
        else:
            if buf:
                chunks.append(buf)
            if len(p) <= size:
                buf = p
            else:  # 超长段落滑动窗口切分
                for i in range(0, len(p), size - overlap):
                    chunks.append(p[i : i + size])
                buf = ""
    if buf:
        chunks.append(buf)
    return chunks


def _doc_hash(text: str) -> str:
    return hashlib.md5(text.encode("utf-8")).hexdigest()


def reindex(session: Session) -> dict:
    """全量重建知识库索引，返回文档数 / 知识块数。"""
    session.exec(delete(KnowledgeChunk))  # type: ignore[arg-type]
    docs = sorted(KNOWLEDGE_DIR.glob("*.md"))
    total = 0
    for doc in docs:
        text = doc.read_text(encoding="utf-8")
        title = doc.stem.split("_", 1)[-1]
        h = _doc_hash(text)
        for i, chunk in enumerate(chunk_markdown(text)):
            session.add(
                KnowledgeChunk(
                    doc_title=title,
                    chunk_index=i,
                    content=chunk,
                    embedding=json.dumps(embed_text(f"{title}\n{chunk}"), ensure_ascii=False),
                    doc_hash=h,
                )
            )
            total += 1
    session.commit()
    return {"docs": len(docs), "chunks": total}


def ensure_index(session: Session) -> int:
    count = len(session.exec(select(KnowledgeChunk)).all())
    if count == 0:
        reindex(session)
        count = len(session.exec(select(KnowledgeChunk)).all())
    return count


def search(session: Session, query: str, top_k: int = 3) -> list[dict]:
    ensure_index(session)
    qv = embed_text(query)
    rows = session.exec(select(KnowledgeChunk)).all()
    scored = []
    for row in rows:
        try:
            vec = json.loads(row.embedding)
        except json.JSONDecodeError:
            continue
        scored.append((cosine(qv, vec), row))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [
        {"doc_title": r.doc_title, "content": r.content, "score": round(s, 4)}
        for s, r in scored[:top_k]
        if s > 0.02
    ]


def list_docs() -> list[dict]:
    docs = []
    for p in sorted(KNOWLEDGE_DIR.glob("*.md")):
        text = p.read_text(encoding="utf-8")
        docs.append({"title": p.stem.split("_", 1)[-1], "file": p.name, "chars": len(text)})
    return docs