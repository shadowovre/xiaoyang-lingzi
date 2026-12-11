"""重置演示数据：清空所有表并重新写入种子数据 + 重建知识库索引。

用法：python scripts/reset_demo.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlmodel import Session, SQLModel  # noqa: E402

from app.core.database import engine, init_db  # noqa: E402
from app.services import rag  # noqa: E402
from app.services.seed import seed_demo  # noqa: E402


def main() -> None:
    SQLModel.metadata.drop_all(engine)
    init_db()
    with Session(engine) as session:
        created = seed_demo(session)
        stats = rag.reindex(session)
    print(f"数据库已重置，种子账号创建：{created}，知识库索引：{stats}")


if __name__ == "__main__":
    main()