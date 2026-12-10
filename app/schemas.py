"""Pydantic 请求 / 响应模型（参数验证层）。"""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


# ---------------- 鉴权 ----------------
class UserRegister(BaseModel):
    username: str = Field(min_length=2, max_length=32)
    password: str = Field(min_length=6, max_length=64)
    full_name: str = Field(default="", max_length=32)
    role: str = Field(default="elder", pattern="^(elder|family)$")
    age: int | None = Field(default=None, ge=0, le=120)
    linked_elder_username: str | None = None


class UserLogin(BaseModel):
    username: str
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    role: str
    full_name: str
    age: int | None = None
    linked_elder_id: int | None = None


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


# ---------------- 药品 ----------------
class MedicineCreate(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    generic_name: str = ""
    spec: str = ""
    usage_dosage: str = ""
    contraindications: str = ""
    precautions: str = ""
    expiry_date: str = ""
    source: str = "manual"


class MedicineUpdate(BaseModel):
    name: str | None = None
    generic_name: str | None = None
    spec: str | None = None
    usage_dosage: str | None = None
    contraindications: str | None = None
    precautions: str | None = None
    expiry_date: str | None = None


class MedicineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    name: str
    generic_name: str = ""
    spec: str = ""
    usage_dosage: str = ""
    contraindications: str = ""
    precautions: str = ""
    expiry_date: str = ""
    image_path: str = ""
    source: str = "manual"
    created_at: datetime


# ---------------- 服药计划 ----------------
class PlanCreate(BaseModel):
    medicine_id: int | None = None
    medicine_name: str = Field(default="", max_length=64)
    dose: str = Field(default="1片", max_length=32)
    times: list[str] = Field(default_factory=lambda: ["08:00"], description="HH:MM 列表")
    start_date: str = ""
    end_date: str = ""
    notes: str = ""


class PlanUpdate(BaseModel):
    dose: str | None = None
    times: list[str] | None = None
    end_date: str | None = None
    notes: str | None = None
    active: bool | None = None


class PlanRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    medicine_id: int | None
    medicine_name: str
    dose: str
    times: list[str]
    start_date: str
    end_date: str
    notes: str
    active: bool
    created_at: datetime


# ---------------- 服药记录 / 日程 ----------------
class MedicationLogCreate(BaseModel):
    plan_id: int | None = None
    medicine_name: str = ""
    status: str = Field(default="taken", pattern="^(taken|skipped)$")
    note: str = ""


class MedicationLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    user_id: int
    plan_id: int | None
    medicine_name: str
    status: str
    note: str
    created_at: datetime


class ScheduleItem(BaseModel):
    reminder_id: int | None = None
    plan_id: int
    medicine_name: str
    dose: str
    time: str
    status: str = "pending"


# ---------------- 对话 ----------------
class ChatRequest(BaseModel):
    message: str = Field(default="", max_length=2000)
    session_id: str = Field(default="default", max_length=64)
    image_id: int | None = Field(default=None, description="前端先调用 /api/vision/recognize 得到的药品 ID")
    speak: bool = Field(default=False, description="是否同时在响应中附带 TTS 音频地址")


class ChatResponse(BaseModel):
    reply: str
    session_id: str
    mode: str
    tool_trace: list[dict] = Field(default_factory=list)
    audio_url: str | None = None


# ---------------- 语音 ----------------
class TTSRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    voice: str | None = None
    rate: str | None = None


class TTSResponse(BaseModel):
    audio_url: str
    engine: str
    cached: bool = False


class ASRResponse(BaseModel):
    text: str
    engine: str


# ---------------- 视觉 ----------------
class VisionResponse(BaseModel):
    medicine: MedicineRead
    engine: str
    is_new: bool
    warnings: list[str] = Field(default_factory=list)
    speak_text: str = ""


# ---------------- 知识库 ----------------
class KnowledgeHit(BaseModel):
    doc_title: str
    content: str
    score: float


class SearchResponse(BaseModel):
    query: str
    hits: list[KnowledgeHit]


# ---------------- 家属端 ----------------
class FamilyOverview(BaseModel):
    elder_name: str
    today_total: int
    today_taken: int
    adherence_rate: float
    plans: list[PlanRead]
    today_schedule: list[ScheduleItem]
    recent_logs: list[MedicationLogRead]
    alerts: list[str]
    weekly: list[dict]