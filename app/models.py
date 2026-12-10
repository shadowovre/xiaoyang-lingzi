"""SQLModel 数据表定义（对应 SDD 技术设计文档 §4 数据模型）。"""
from datetime import datetime

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel

NAIVE_DT = DateTime(timezone=False)


def now() -> datetime:
    return datetime.now()


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: int | None = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    hashed_password: str
    role: str = Field(default="elder", description="elder=老人端 / family=家属端")
    full_name: str = ""
    age: int | None = None
    linked_elder_id: int | None = Field(default=None, description="家属账号绑定的老人用户 ID")
    created_at: datetime = Field(default_factory=now, sa_type=NAIVE_DT)


class Medicine(SQLModel, table=True):
    __tablename__ = "medicines"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="users.id")
    name: str = ""
    generic_name: str = ""
    spec: str = ""
    usage_dosage: str = ""
    contraindications: str = ""
    precautions: str = ""
    expiry_date: str = ""
    image_path: str = ""
    source: str = Field(default="manual", description="vision=拍照识别 / manual=手动录入")
    raw_json: str = Field(default="", description="视觉模型原始结构化结果")
    created_at: datetime = Field(default_factory=now, sa_type=NAIVE_DT)


class MedicationPlan(SQLModel, table=True):
    __tablename__ = "medication_plans"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="users.id")
    medicine_id: int | None = Field(default=None, foreign_key="medicines.id")
    medicine_name: str = ""
    dose: str = "1片"
    times: str = Field(default='["08:00"]', description="每日服药时间点，JSON 数组字符串")
    start_date: str = ""
    end_date: str = ""
    notes: str = ""
    active: bool = True
    created_at: datetime = Field(default_factory=now, sa_type=NAIVE_DT)


class ReminderLog(SQLModel, table=True):
    __tablename__ = "reminder_logs"

    id: int | None = Field(default=None, primary_key=True)
    plan_id: int = Field(index=True, foreign_key="medication_plans.id")
    user_id: int = Field(index=True, foreign_key="users.id")
    remind_date: str = Field(index=True)
    remind_time: str = ""
    status: str = Field(default="pending", description="pending/taken/missed/skipped")
    created_at: datetime = Field(default_factory=now, sa_type=NAIVE_DT)
    handled_at: datetime | None = Field(default=None, sa_type=NAIVE_DT)


class MedicationLog(SQLModel, table=True):
    __tablename__ = "medication_logs"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="users.id")
    plan_id: int | None = Field(default=None, foreign_key="medication_plans.id")
    medicine_name: str = ""
    status: str = Field(default="taken", description="taken=已服用 / skipped=跳过")
    note: str = ""
    created_at: datetime = Field(default_factory=now, sa_type=NAIVE_DT)


class ChatMessage(SQLModel, table=True):
    __tablename__ = "chat_messages"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="users.id")
    session_id: str = Field(default="default", index=True)
    role: str = Field(default="user", description="user/assistant/tool")
    content: str = ""
    created_at: datetime = Field(default_factory=now, sa_type=NAIVE_DT)


class KnowledgeChunk(SQLModel, table=True):
    __tablename__ = "knowledge_chunks"

    id: int | None = Field(default=None, primary_key=True)
    doc_title: str = ""
    chunk_index: int = 0
    content: str = ""
    embedding: str = Field(default="[]", description="本地向量（JSON 数组）")
    doc_hash: str = ""


class AgentTrace(SQLModel, table=True):
    """记录智能体每一次工具调用，供答辩演示「决策过程」与过程性追溯。"""

    __tablename__ = "agent_traces"

    id: int | None = Field(default=None, primary_key=True)
    user_id: int = Field(index=True, foreign_key="users.id")
    tool_name: str = ""
    arguments: str = ""
    result: str = ""
    created_at: datetime = Field(default_factory=now, sa_type=NAIVE_DT)