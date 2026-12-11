"""用药知识库接口：检索（RAG）、重建索引、文档列表。"""
from fastapi import APIRouter, Depends, Query
from sqlmodel import Session

from app.api.deps import get_current_user
from app.core.database import get_session
from app.models import User
from app.schemas import KnowledgeHit, SearchResponse
from app.services import rag

router = APIRouter(prefix="/api/knowledge", tags=["知识库 RAG"])


@router.get("/search", response_model=SearchResponse, summary="检索用药知识库")
def search(q: str = Query(min_length=1, max_length=200), top_k: int = Query(default=3, ge=1, le=10),
           _: User = Depends(get_current_user), session: Session = Depends(get_session)) -> SearchResponse:
    hits = rag.search(session, q, top_k=top_k)
    return SearchResponse(query=q, hits=[KnowledgeHit(**h) for h in hits])


@router.post("/reindex", summary="重建向量索引")
def reindex(_: User = Depends(get_current_user), session: Session = Depends(get_session)) -> dict:
    return rag.reindex(session)


@router.get("/docs", summary="知识库文档列表")
def docs(_: User = Depends(get_current_user)) -> list[dict]:
    return rag.list_docs()