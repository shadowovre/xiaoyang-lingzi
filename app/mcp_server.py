"""MCP Server（stdio）：把「小阳灵子」的核心工具以标准 Model Context Protocol 暴露给任意 MCP 客户端。

与 Web 端的 Function Calling 工具复用同一套领域服务（app/services/medication.py、rag.py），
演示「同一业务能力、两种智能体接入方式」：内置 Function Calling + 标准 MCP。

启动：python -m app.mcp_server
兼容 mcp 1.x (FastMCP) 与 mcp 2.x (MCPServer)。
"""
from __future__ import annotations

import json

from sqlmodel import Session

from app.core.database import engine, init_db
from app.services import medication, rag

try:  # mcp >= 2
    from mcp.server.mcpserver import MCPServer as _Server
except ImportError:  # mcp 1.x
    from mcp.server.fastmcp import FastMCP as _Server  # type: ignore

mcp = _Server("xiaoyang-lingzi")
init_db()


@mcp.tool()
def search_drug_knowledge(query: str) -> str:
    """检索老年人用药知识库（RAG），返回最相关的知识片段。"""
    with Session(engine) as session:
        hits = rag.search(session, query, top_k=3)
    if not hits:
        return "知识库未检索到相关内容"
    return "\n\n".join(f"【{h['doc_title']}】{h['content']}" for h in hits)


@mcp.tool()
def list_medication_plans(user_id: int) -> str:
    """查询指定用户的全部服药计划。"""
    with Session(engine) as session:
        plans = [p for p in medication.active_plans(session, user_id) if p.active]
        if not plans:
            return "当前没有服药计划"
        return "\n".join(
            f"计划ID={p.id}：{p.medicine_name}，每次{p.dose}，每日 {'、'.join(medication.plan_times(p))}" for p in plans
        )


@mcp.tool()
def get_today_schedule(user_id: int) -> str:
    """查询指定用户今天的服药日程与完成状态。"""
    with Session(engine) as session:
        items = medication.today_schedule(session, user_id)
    if not items:
        return "今天没有服药安排"
    label = {"taken": "已服用", "pending": "待服用", "skipped": "已跳过", "missed": "已漏服"}
    return "\n".join(f"{it['time']} {it['medicine_name']} 每次{it['dose']}（{label.get(it['status'], it['status'])}）" for it in items)


@mcp.tool()
def create_medication_plan(user_id: int, medicine_name: str, dose: str, times: list[str], notes: str = "") -> str:
    """为指定用户创建服药提醒计划，times 为 HH:MM 时间点列表。"""
    with Session(engine) as session:
        plan = medication.create_plan(session, user_id, None, medicine_name, dose, times, notes=notes)
        return f"已创建服药计划（ID={plan.id}）：{plan.medicine_name}，每次{plan.dose}，每日 {'、'.join(medication.plan_times(plan))}"


@mcp.tool()
def record_medication(user_id: int, take: bool, medicine_name: str = "") -> str:
    """记录服药打卡：take=true 已服用，take=false 跳过。"""
    with Session(engine) as session:
        log = medication.record_medication(session, user_id, None, medicine_name, status="taken" if take else "skipped")
        return f"已记录：{log.medicine_name or '本次用药'} {'已服用' if take else '已跳过'}"


@mcp.tool()
def get_medication_adherence(user_id: int, days: int = 7) -> str:
    """统计指定用户近 N 天的按时服药依从率。"""
    with Session(engine) as session:
        stat = medication.adherence(session, user_id, max(1, min(days, 30)))
    return json.dumps(stat, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run(transport="stdio")