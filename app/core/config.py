"""全局配置：统一从环境变量 / .env 读取，禁止在代码中硬编码密钥。"""
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
DATA_DIR = BASE_DIR / "data"
UPLOAD_DIR = DATA_DIR / "uploads"
AUDIO_DIR = DATA_DIR / "audio"
KNOWLEDGE_DIR = BASE_DIR / "knowledge"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"), env_file_encoding="utf-8", extra="ignore", populate_by_name=True
    )

    app_name: str = "小阳灵子"
    version: str = "1.0.0"
    debug: bool = False

    # ---- 大模型（OpenAI 兼容协议）----
    llm_api_key: str = Field(
        default="",
        validation_alias=AliasChoices("LLM_API_KEY", "DASHSCOPE_API_KEY", "Dashscope_API_Key"),
    )
    llm_base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    llm_model: str = "qwen-plus"
    llm_vision_model: str = "qwen-vl-plus"
    llm_timeout: float = 60.0

    # ---- 数据库 / 鉴权 ----
    database_url: str = f"sqlite:///{DATA_DIR / 'app.db'}"
    jwt_secret: str = "dev-only-secret-change-me-before-production-2026"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 720

    # ---- 语音 ----
    tts_voice: str = "zh-CN-XiaoxiaoNeural"
    tts_rate: str = "+0%"
    asr_api_key: str = ""
    asr_model: str = "paraformer-realtime-v2"

    # ---- 其他 ----
    web_search_enabled: bool = True
    reminder_scan_interval: int = 20
    max_upload_mb: int = 8
    agent_max_steps: int = 4

    @property
    def llm_enabled(self) -> bool:
        """是否配置了真实大模型 Key；未配置时进入离线演示模式。"""
        return bool(self.llm_api_key.strip())

    @property
    def mode(self) -> str:
        return "live" if self.llm_enabled else "demo"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
for _d in (DATA_DIR, UPLOAD_DIR, AUDIO_DIR):
    _d.mkdir(parents=True, exist_ok=True)