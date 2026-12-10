"""智能体工具集（Function Calling）：每个工具 = JSON Schema 声明 + 异步执行函数。

工具清单：
1. recognize_medicine_box   识别本轮上传的药盒图片（多模态，结果已入库）
2. search_drug_knowledge    检索本地用药知识库（RAG + 向量检索）
3. create_medication_plan   创建服药计划（写入数据库，定时任务据此提醒）
4. list_medication_plans    查询正在服用的药物清单
5. get_today_schedule       查询今日服药日程与完成情况
6. record_medication        服药打卡（已服用 / 跳过）
7. get_medication_adherence 查询近 N 天用药依从率
8. search_web_info          联网搜索药品公开信息
"""
from __future__ import annotations

import json

from sqlmodel import Session, select

from app.models import Medicine, User
from app.services import medication, rag, websearch
from app.services.vision import medicine_summary

SYSTEM_PROMPT = """你是「小阳灵子」，一位像暖阳一样耐心、细致、说话通俗的居家用药管家，服务对象主要是不太会操作手机的老年人。
你要遵守：
1. 涉及药名、用法、禁忌、相互作用等事实时，必须先调用工具（recognize_medicine_box / search_drug_knowledge / search_web_info）核对，绝不凭空编造；
2. 设置提醒、查日程、打卡、查依从率必须调用对应工具完成，不要只口头答应；
3. 语气温和、句子短、少用术语，每次不超过 4 句话，适合语音朗读；不要使用 Markdown 表格、代码块和 emoji；
4. 涉及剂量或禁忌时，在结尾轻声提醒「具体用药请以说明书和医生、药师意见为准」；
5. 用户上传了药盒图片时，先调用 recognize_medicine_box 查看识别结果，再回答或创建提醒；
6. 遇到不确定或超出能力范围的问题，先说明「小阳灵子拿不准」，再建议咨询社区医生或药师，不夸大、不吓唬老人。"""

TOOL_SCHEMAS: list[dict] = [
    {
        "type": "function",
        "function": {
            "name": "recognize_medicine_box",
            "description": "查看本轮用户上传的药盒图片识别结果（药名、规格、用法用量、禁忌、注意事项、有效期）。当用户上传药盒图片或问图片里的药时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_drug_knowledge",
            "description": "检索本地老年人用药知识库，获取药品说明书摘要、用法用量、禁忌、相互作用、漏服处理等权威科普内容。",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "检索关键词，如 布洛芬 禁忌 老年人"}},
                "required": ["query"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_medication_plan",
            "description": "为用户创建服药提醒计划并写入数据库，定时任务会按 times 中的时间点通过 WebSocket 推送提醒。",
            "parameters": {
                "type": "object",
                "properties": {
                    "medicine_id": {"type": "integer", "description": "已识别或已存在的药品 ID，优先传这个"},
                    "medicine_name": {"type": "string", "description": "药品名称（未提供 medicine_id 时使用）"},
                    "dose": {"type": "string", "description": "每次剂量，如 1片、2粒、5mg"},
                    "times": {"type": "array", "items": {"type": "string"}, "description": "每日服药时间点，HH:MM 格式，如 [\"08:00\",\"20:00\"]"},
                    "notes": {"type": "string", "description": "备注，如 饭后服用"},
                },
                "required": ["times"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_medication_plans",
            "description": "查询当前用户所有正在执行的服药计划。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_today_schedule",
            "description": "查询用户今天的服药日程：什么时间、吃哪种药、每次多少、是否已服用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "record_medication",
            "description": "记录用户本次服药打卡（已服用 taken 或 跳过 skipped）。",
            "parameters": {
                "type": "object",
                "properties": {
                    "take": {"type": "boolean", "description": "true=已经吃了，false=没吃/跳过"},
                    "medicine_name": {"type": "string", "description": "药名，可不填，默认匹配当前计划"},
                },
                "required": ["take"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_medication_adherence",
            "description": "统计用户近 N 天的按时服药依从率（按时次数/应服次数）以及每日明细。",
            "parameters": {
                "type": "object",
                "properties": {"days": {"type": "integer", "description": "统计天数，默认 7", "default": 7}},
                "required": [],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_web_info",
            "description": "联网搜索药品或健康相关的公开信息，适用于知识库之外的通用问题。",
            "parameters": {
                "type": "object",
                "properties": {"query": {"type": "string", "description": "搜索关键词"}},
                "required": ["query"],
            },
        },
    },
]


def _find_medicine(session: Session, user_id: int, medicine_id: int | None, name: str | None) -> Medicine | None:
    if medicine_id:
        med = session.get(Medicine, medicine_id)
        if med and med.user_id == user_id:
            return med
    if name:
        meds = session.exec(select(Medicine).where(Medicine.user_id == user_id)).all()
        for med in meds:
            if name in med.name or med.name in name or (med.generic_name and med.generic_name in name):
                return med
    return None


async def execute_tool(session: Session, user_id: int, name: str, args: dict, ctx: dict | None = None) -> str:
    """执行工具并返回文本结果（供 LLM 继续推理）。"""
    ctx = ctx or {}
    try:
        if name == "recognize_medicine_box":
            med: Medicine | None = ctx.get("image")
            if med is None:
                return "本轮没有收到药盒图片。请提示用户先点击相机按钮拍照或上传药盒照片。"
            warnings = ctx.get("image_warnings") or []
            extra = ("；".join(warnings)) if warnings else "有效期正常"
            return f"药盒识别完成（已入库）：{medicine_summary(med)}；{extra}"

        if name == "search_drug_knowledge":
            query = str(args.get("query") or "").strip()
            hits = rag.search(session, query, top_k=3)
            if not hits:
                return "知识库中未检索到相关内容，可尝试调用 search_web_info 联网查询，或建议用户咨询医生药师。"
            return "\n\n".join(f"【{h['doc_title']}】{h['content']}" for h in hits)

        if name == "create_medication_plan":
            med = _find_medicine(session, user_id, args.get("medicine_id"), args.get("medicine_name"))
            if med is None and ctx.get("image") is not None and not args.get("medicine_name"):
                med = ctx["image"]
            if med is None:
                return "未找到对应药品，请先上传药盒图片识别，或告知准确的药名。"
            times = args.get("times") or ["08:00"]
            if isinstance(times, str):
                times = [t.strip() for t in times.replace("，", ",").split(",") if t.strip()]
            plan = medication.create_plan(
                session,
                user_id,
                medicine_id=med.id,
                medicine_name=med.name,
                dose=str(args.get("dose") or "1片"),
                times=list(times),
                notes=str(args.get("notes") or ""),
            )
            return (
                f"已创建服药计划（计划ID={plan.id}）：{plan.medicine_name}，每次{plan.dose}，"
                f"每日 {('、'.join(medication.plan_times(plan)))} 提醒，从 {plan.start_date} 开始。"
            )

        if name == "list_medication_plans":
            plans = [p for p in medication.active_plans(session, user_id) if p.active]
            if not plans:
                return "当前没有正在执行的服药计划。"
            return "\n".join(
                f"计划ID={p.id}：{p.medicine_name}，每次{p.dose}，每日 {'、'.join(medication.plan_times(p))}，备注：{p.notes or '无'}"
                for p in plans
            )

        if name == "get_today_schedule":
            items = medication.today_schedule(session, user_id)
            if not items:
                return "今天没有服药安排。"
            label = {"taken": "已服用", "pending": "待服用", "skipped": "已跳过", "missed": "已漏服"}
            return "\n".join(
                f"{it['time']} {it['medicine_name']} 每次{it['dose']}（{label.get(it['status'], it['status'])}）" for it in items
            )

        if name == "record_medication":
            take = bool(args.get("take", True))
            status = "taken" if take else "skipped"
            med_name = str(args.get("medicine_name") or "")
            if not med_name:
                due = [it for it in medication.today_schedule(session, user_id) if it["status"] == "pending"]
                if due:
                    med_name = due[0]["medicine_name"]
            log = medication.record_medication(session, user_id, None, med_name, status=status)
            if status == "taken":
                return f"打卡成功：{log.medicine_name or '本次用药'} 已记录为已服用，时间 {log.created_at.strftime('%H:%M')}。"
            return f"已记录：{log.medicine_name or '本次用药'} 本次跳过。"

        if name == "get_medication_adherence":
            days = int(args.get("days") or 7)
            days = max(1, min(days, 30))
            stat = medication.adherence(session, user_id, days)
            detail = "；".join(f"{w['date'][5:]} {w['taken']}/{w['due']}" for w in stat["weekly"])
            return f"近{days}天应服药{stat['due']}次，按时服用{stat['taken']}次，依从率{stat['rate']}%。每日明细：{detail}"

        if name == "search_web_info":
            query = str(args.get("query") or "").strip()
            results = await websearch.search_web(query)
            if not results:
                hits = rag.search(session, query, top_k=2)
                if hits:
                    return "联网搜索暂不可用，已从本地知识库找到参考：" + "\n\n".join(
                        f"【{h['doc_title']}】{h['content'][:220]}" for h in hits
                    )
                return "联网搜索暂不可用，且本地知识库没有找到相关内容，请建议用户咨询医生或药师。"
            return "\n".join(f"【{r['title']}】{r['snippet']}（来源：{r['url']}）" for r in results[:3])

        return f"未知工具：{name}"
    except Exception as exc:  # 工具异常不应导致对话崩溃
        return f"工具执行出错：{exc}"