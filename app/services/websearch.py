"""联网搜索：Bing / DuckDuckGo HTML 结果轻量解析，用于补充药品说明书之外的公开信息。

搜索不可用（断网、被限流）时返回空列表，由上层降级到本地知识库 RAG。
"""
from __future__ import annotations

import html
import re

import httpx

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
_TAG_RE = re.compile(r"<[^>]+>")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(_TAG_RE.sub("", s))).strip()


async def _bing(query: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=8, headers={"User-Agent": UA}) as client:
        r = await client.get("https://cn.bing.com/search", params={"q": query, "setlang": "zh-CN"})
        r.raise_for_status()
    items = re.findall(r'<li class="b_algo".*?</li>', r.text, flags=re.S)
    out = []
    for it in items[:4]:
        m = re.search(r'<h2[^>]*><a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', it, flags=re.S)
        p = re.search(r"<p[^>]*>(.*?)</p>", it, flags=re.S)
        if m:
            out.append({"title": _clean(m.group(2)), "url": m.group(1), "snippet": _clean(p.group(1)) if p else ""})
    return out


async def _ddg(query: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=8, headers={"User-Agent": UA}) as client:
        r = await client.post("https://html.duckduckgo.com/html/", data={"q": query})
        r.raise_for_status()
    out = []
    for block in re.findall(r'<a rel="nofollow" class="result__a" href="([^"]+)">(.*?)</a>.*?class="result__snippet"[^>]*>(.*?)</a>',
                            r.text, flags=re.S)[:4]:
        out.append({"title": _clean(block[1]), "url": block[0], "snippet": _clean(block[2])})
    return out


async def search_web(query: str) -> list[dict]:
    for engine in (_bing, _ddg):
        try:
            res = await engine(query)
            if res:
                return res
        except Exception:
            continue
    return []