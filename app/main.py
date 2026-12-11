"""FastAPI 应用入口：路由注册、静态资源、生命周期（建表 / 种子数据 / 知识库索引 / 定时任务）。"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlmodel import Session

from app.api import auth, chat, family, knowledge, logs, medicines, plans, system, vision, voice
from app.core.config import AUDIO_DIR, BASE_DIR, UPLOAD_DIR, settings
from app.core.database import engine, init_db
from app.services import rag, scheduler
from app.services.seed import seed_demo
from app.services.ws import manager

STATIC_DIR = BASE_DIR / "app" / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    with Session(engine) as session:
        seed_demo(session)
        rag.ensure_index(session)
    scheduler.start_scheduler()
    yield
    scheduler.stop_scheduler()
    await manager.close_all()


app = FastAPI(
    title=f"{settings.app_name} API",
    version=settings.version,
    description="面向居家养老场景的用药提醒与药盒识别智能体（Python + FastAPI + Function Calling + RAG + 语音/视觉）",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware, allow_origins=["*"], allow_credentials=True, allow_methods=["*"], allow_headers=["*"]
)

for r in (auth, medicines, plans, logs, vision, voice, chat, knowledge, family, system):
    app.include_router(r.router)

app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")
app.mount("/audio", StaticFiles(directory=str(AUDIO_DIR)), name="audio")


@app.get("/", include_in_schema=False)
def index() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/family", include_in_schema=False)
def family_page() -> FileResponse:
    return FileResponse(str(STATIC_DIR / "family.html"))