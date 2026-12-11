"""智能体核心：Function Calling 推理循环（支持流式输出 + 工具决策轨迹）。"""
from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator

from sqlmodel import Session, select

from app.core.config import settings
from app.models import AgentTrace, ChatMessage, Medicine
from app.services import mock_brain
from app.services.llm import LLMError, llm
from app.services.tools import SYSTEM_PROMPT, TOOL_SCHEMAS, execute_tool


def _load_history(session: Session, user_id: int, session_id: str, limit: int = 10) -> list[dict]:
    rows = session.exec(
        select(ChatMessage)
        .where(ChatMessage.user_id == user_id, ChatMessage.session_id == session_id)
        .order_by(ChatMessage.id.desc())  # type: ignore[union-attr]
        .limit(limit)
    ).all()
    return [{"role": r.role, "content": r.content} for r in reversed(rows) if r.role in ("user", "assistant")]


def _save_message(session: Session, user_id: int, session_id: str, role: str, content: str) -> None:
    session.add(ChatMessage(user_id=user_id, session_id=session_id, role=role, content=content))
    session.commit()


def _save_trace(session: Session, user_id: int, name: str, args: dict, result: str) -> None:
    session.add(
        AgentTrace(
            user_id=user_id,
            tool_name=name,
            arguments=json.dumps(args, ensure_ascii=False)[:500],
            result=result[:1000],
        )
    )
    session.commit()


async def _run_mock(session: Session, user_id: int, message: str, ctx: dict) -> AsyncIterator[dict]:
    called: list[tuple[str, dict, str]] = []
    reply = ""
    for _ in range(settings.agent_max_steps + 1):
        action = mock_brain.decide(session, user_id, message, ctx, called)
        if action["type"] == "call":
            name, args = action["name"], action.get("arguments") or {}
            yield {"type": "tool_start", "name": name, "arguments": args}
            result = await execute_tool(session, user_id, name, args, ctx)
            called.append((name, args, result))
            _save_trace(session, user_id, name, args, result)
            yield {"type": "tool_result", "name": name, "result": result[:400]}
            continue
        reply = action["text"]
        for i in range(0, len(reply), 4):
            yield {"type": "token", "content": reply[i : i + 4]}
            await asyncio.sleep(0.012)
        break
    yield {"type": "done", "reply": reply, "trace": [{"tool": c[0], "arguments": c[1], "result": c[2][:300]} for c in called]}


async def _run_live(session: Session, user_id: int, message: str, ctx: dict, history: list[dict]) -> AsyncIterator[dict]:
    image: Medicine | None = ctx.get("image")
    user_content = message or ("请帮我看看这个药" if image else "")
    if image is not None:
        user_content += (
            f"\n[系统提示：用户本轮上传了药盒图片，已完成视觉识别并入库：药品ID={image.id}，名称={image.name}，"
            f"规格={image.spec}。请先调用 recognize_medicine_box 查看完整识别结果再回答。]"
        )
    messages: list[dict] = [{"role": "system", "content": SYSTEM_PROMPT}, *history, {"role": "user", "content": user_content}]
    trace: list[dict] = []
    final_parts: list[str] = []
    for _ in range(settings.agent_max_steps):
        calls: list[dict] = []
        content = ""
        async for ev in llm.stream_chat(messages, TOOL_SCHEMAS):
            if ev["type"] == "token":
                content += ev["content"]
                yield {"type": "token", "content": ev["content"]}
            elif ev["type"] == "tool_calls":
                calls = ev["calls"]
        if not calls:
            final_parts.append(content)
            break
        messages.append({"role": "assistant", "content": content or None, "tool_calls": [
            {"id": c["id"], "type": "function", "function": {"name": c["name"], "arguments": c["arguments"] or "{}"}}
            for c in calls
        ]})
        for c in calls:
            try:
                args = json.loads(c["arguments"] or "{}")
                if not isinstance(args, dict):
                    args = {}
            except json.JSONDecodeError:
                args = {}
            yield {"type": "tool_start", "name": c["name"], "arguments": args}
            result = await execute_tool(session, user_id, c["name"], args, ctx)
            trace.append({"tool": c["name"], "arguments": args, "result": result[:300]})
            _save_trace(session, user_id, c["name"], args, result)
            yield {"type": "tool_result", "name": c["name"], "result": result[:400]}
            messages.append({"role": "tool", "tool_call_id": c["id"], "content": result})
    yield {"type": "done", "reply": "".join(final_parts).strip() or content, "trace": trace}


async def run_agent_stream(
    session: Session, user_id: int, message: str, session_id: str = "default", ctx: dict | None = None
) -> AsyncIterator[dict]:
    """智能体流式入口。事件：token / tool_start / tool_result / error / done。"""
    ctx = ctx or {}
    history = _load_history(session, user_id, session_id)
    if message:
        _save_message(session, user_id, session_id, "user", message)

    reply = ""
    trace: list[dict] = []
    if llm.is_mock:
        async for ev in _run_mock(session, user_id, message, ctx):
            if ev["type"] == "done":
                reply, trace = ev["reply"], ev["trace"]
            else:
                yield ev
    else:
        try:
            async for ev in _run_live(session, user_id, message, ctx, history):
                if ev["type"] == "done":
                    reply, trace = ev["reply"], ev["trace"]
                else:
                    yield ev
        except LLMError as exc:
            yield {"type": "error", "message": f"{exc}（已切换离线演示回答）"}
            async for ev in _run_mock(session, user_id, message, ctx):
                if ev["type"] == "done":
                    reply, trace = ev["reply"], ev["trace"]
                else:
                    yield ev

    if reply:
        _save_message(session, user_id, session_id, "assistant", reply)
    yield {"type": "done", "reply": reply, "trace": trace, "mode": settings.mode}


async def run_agent(session: Session, user_id: int, message: str, session_id: str = "default", ctx: dict | None = None) -> dict:
    """非流式封装（/api/chat 使用）。"""
    reply, trace, mode = "", [], settings.mode
    async for ev in run_agent_stream(session, user_id, message, session_id, ctx):
        if ev["type"] == "done":
            reply, trace, mode = ev["reply"], ev["trace"], ev.get("mode", mode)
    return {"reply": reply, "trace": trace, "mode": mode}