"""离线演示「大脑」：未配置大模型 Key 时的确定性决策器。

作用：不调用任何外部 API，用规则模拟 Function Calling 的「工具选择 -> 观察结果 -> 组织回答」
完整链路，保证课堂现场在断网 / 无 Key 环境下也能演示语音、视觉、提醒等全部业务。
配置 LLM_API_KEY 后，智能体走真实大模型推理，本模块不参与。
"""
from __future__ import annotations

import re

from sqlmodel import Session, select

from app.models import Medicine
from app.services import medication

KNOWLEDGE_KW = [
    "怎么吃", "怎么用", "用量", "用法", "禁忌", "副作用", "不良反应", "相互作用", "一起吃", "同吃",
    "能吃吗", "注意事项", "注意什么", "过期", "漏服", "忘了吃怎么办", "保存", "储存", "孕妇", "怀孕",
    "饭前", "饭后", "空腹", "说明书",
]
REMIND_KW = ["提醒", "闹钟", "按时提醒", "每天", "定时", "吃药计划", "设个", "安排"]
RECORD_TAKEN_KW = ["吃了", "吃过", "吃过了", "已服用", "刚吃", "打卡", "服用了", "吃完了", "吃完药"]
RECORD_SKIP_KW = ["没吃", "不吃了", "跳过", "忘记吃", "忘吃了"]
ADHERENCE_KW = ["依从", "按时吃", "周报", "统计", "规律", "坚持", "表现", "完成率", "按时率"]
LIST_KW = ["我的药", "在吃什么", "哪些药", "药品清单", "药单", "吃的什么药", "用药清单"]
WEB_KW = ["搜索", "上网", "网上查", "最新", "联网", "新闻", "查一下"]
GREET_KW = ["你好", "您好", "你是谁", "能做什么", "怎么用", "帮助"]


def _has(text: str, kws: list[str]) -> bool:
    return any(k in text for k in kws)


def parse_times(text: str) -> list[str]:
    times: list[str] = []
    for m in re.finditer(r"(早上|上午|中午|下午|晚上|睡前|早|晚|中)?\s*(\d{1,2})\s*(?:点|时|:|：)\s*(半|\d{1,2})?\s*分?", text):
        period, hh, mm = m.group(1) or "", int(m.group(2)), m.group(3)
        if hh > 23:
            continue
        if period in ("下午", "晚上", "晚") and hh < 12:
            hh += 12
        minute = 30 if mm == "半" else int(mm) if mm and mm.isdigit() else 0
        if minute <= 59:
            times.append(f"{hh:02d}:{minute:02d}")
    if not times:
        if re.search(r"(三次|3次|一日三|一天三)", text):
            times = ["08:00", "12:00", "18:00"]
        elif re.search(r"(两次|2次|一日两|一天两|早晚)", text):
            times = ["08:00", "20:00"]
        elif re.search(r"(一次|1次|一日一|一天一|每日)", text):
            times = ["08:00"]
        else:
            times = ["08:00"]
    return sorted(set(times))


def parse_dose(text: str) -> str:
    m = re.search(r"(\d+(?:\.\d+)?)\s*(片|粒|袋|支|毫升|ml|mL|mg|毫克|g|克|丸)", text)
    return f"{m.group(1)}{m.group(2)}" if m else "1片"


def _find_med(session: Session, user_id: int, text: str) -> Medicine | None:
    for med in session.exec(select(Medicine).where(Medicine.user_id == user_id)).all():
        if med.name and (med.name in text or med.name.replace("胶囊", "").replace("片", "") in text):
            return med
        if med.generic_name and med.generic_name in text:
            return med
    return None


def _extract_drug_name(text: str) -> str:
    """从『提醒我吃xxx片/胶囊』里抽取具体药名；『降压药』这类泛称不抽取，继续追问。"""
    m = re.search(r"(?:吃|服用|用)([\u4e00-\u9fa5A-Za-z0-9]{2,18}?(?:缓释胶囊|缓释片|肠溶片|软胶囊|胶囊|颗粒|口服液|滴丸|片))", text)
    return m.group(1) if m else ""


def _strip_md(text: str) -> str:
    text = re.sub(r"[#>*`]", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _knowledge_answer(results: list[tuple[str, dict, str]], medicine: Medicine | None) -> str:
    if medicine is not None:
        return (
            f"{medicine.name}的用法用量：{medicine.usage_dosage or '见说明书'} "
            f"注意事项：{medicine.precautions or '见说明书'} "
            f"禁忌：{medicine.contraindications or '见说明书'}。具体请以说明书和医生、药师意见为准。"
        )
    result = results[-1][2]
    lines = [_strip_md(x) for x in result.split("\n") if _strip_md(x)]
    body = " ".join(lines).replace("常见非处方药说明书摘要 ", "")
    if len(body) > 150:
        body = body[:150].rsplit("。", 1)[0] + "。"
    return f"根据用药知识库，{body}如果还有不清楚的地方，可以再问我，或者咨询社区医生和药师。"


def _compose(last: tuple[str, dict, str], image: Medicine | None) -> str:
    """根据最后一个工具的结果组织最终回答（单工具任务闭环）。"""
    name, _, last_result = last
    if name == "create_medication_plan":
        return f"好的，已经帮您设置好了！{last_result} 到点我会用语音提醒您，吃完记得跟我说一声哦。"
    if name == "get_today_schedule":
        if last_result == "今天没有服药安排。":
            return "今天暂时没有安排吃药。要是想加一个提醒，把药盒拍给我就行。"
        return f"今天您的吃药安排是这样的：{last_result.replace(chr(10), '；')}。吃完记得告诉我一声。"
    if name == "record_medication":
        return f"好的，{last_result} 坚持按时吃药很棒，继续保持！"
    if name == "get_medication_adherence":
        return f"{last_result} 每天按时吃药，身体会越来越好的。"
    if name == "list_medication_plans":
        return f"您目前在吃的药有：{last_result.replace(chr(10), '；')}"
    if name == "search_web_info":
        return f"我帮您查了一下：{_strip_md(last_result)[:180]}"
    if name == "recognize_medicine_box" and image is not None:
        return _image_intro(image)
    return last_result[:200]


def decide(session: Session, user_id: int, message: str, ctx: dict, called: list[tuple[str, dict, str]]) -> dict:
    """返回 {"type":"call","name":...,"arguments":{...}} 或 {"type":"final","text":...}。"""
    text = (message or "").strip()
    image: Medicine | None = ctx.get("image")
    names = [c[0] for c in called]
    last_result = called[-1][2] if called else ""

    # 1) 有图片且还没看过识别结果 -> 先调用识别工具
    if image is not None and "recognize_medicine_box" not in names:
        return {"type": "call", "name": "recognize_medicine_box", "arguments": {}}

    # 1.5) 单步任务已执行完毕 -> 直接组织最终回答，避免多余的工具调用
    if called and called[-1][0] in (
        "create_medication_plan", "record_medication", "get_today_schedule",
        "get_medication_adherence", "list_medication_plans", "search_web_info",
    ):
        return {"type": "final", "text": _compose(called[-1], image)}

    # 2) 设置提醒
    if _has(text, REMIND_KW):
        if "create_medication_plan" not in names:
            med = image or _find_med(session, user_id, text)
            if med is None:
                drug_name = _extract_drug_name(text)
                if drug_name:
                    med = Medicine(user_id=user_id, name=drug_name, generic_name=drug_name, spec="", source="chat")
                    session.add(med)
                    session.commit()
                    session.refresh(med)
            if med is not None:
                return {
                    "type": "call",
                    "name": "create_medication_plan",
                    "arguments": {
                        "medicine_id": med.id,
                        "medicine_name": med.name,
                        "dose": parse_dose(text),
                        "times": parse_times(text),
                    },
                }
            return {"type": "final", "text": "好的，我来帮您设提醒。请先把药盒拍张照片发给我，或者告诉我药盒上的名字，我先帮您核对用法用量。"}

    # 3) 服药打卡
    if _has(text, RECORD_SKIP_KW) and "漏服" not in text and "怎么办" not in text:
        if "record_medication" not in names:
            return {"type": "call", "name": "record_medication", "arguments": {"take": False}}
    if _has(text, RECORD_TAKEN_KW) and "怎么" not in text and "吗" not in text[-2:]:
        if "record_medication" not in names:
            return {"type": "call", "name": "record_medication", "arguments": {"take": True}}

    # 4) 今日日程 / 依从率 / 药品清单 / 联网
    if ("今天" in text or "今日" in text) and _has(text, ["吃药", "日程", "该吃", "安排", "待办", "药"]):
        if "get_today_schedule" not in names:
            return {"type": "call", "name": "get_today_schedule", "arguments": {}}
    if _has(text, ADHERENCE_KW):
        if "get_medication_adherence" not in names:
            return {"type": "call", "name": "get_medication_adherence", "arguments": {"days": 7}}
    if _has(text, LIST_KW):
        if "list_medication_plans" not in names:
            return {"type": "call", "name": "list_medication_plans", "arguments": {}}
    if _has(text, WEB_KW):
        if "search_web_info" not in names:
            return {"type": "call", "name": "search_web_info", "arguments": {"query": text}}

    # 5) 用药知识问答（RAG）
    if _has(text, KNOWLEDGE_KW) or (image is not None and text):
        if "search_drug_knowledge" not in names:
            query = f"{image.name if image else ''} {text}".strip()
            return {"type": "call", "name": "search_drug_knowledge", "arguments": {"query": query}}

    # 6) 已有工具结果则组织回答
    if called:
        name = called[-1][0]
        if name == "search_drug_knowledge":
            return {"type": "final", "text": _knowledge_answer(called, image)}
        if name == "recognize_medicine_box" and image is not None:
            return {"type": "final", "text": _image_intro(image)}

    # 7) 闲聊 / 兜底
    if _has(text, GREET_KW) or not text:
        return {
            "type": "final",
            "text": "您好，我是小阳灵子，您的居家用药小管家。您可以拍药盒问我怎么吃，也可以说“每天8点提醒我吃降压药”，或者问我“今天该吃什么药”。",
        }
    if "search_drug_knowledge" not in names:
        return {"type": "call", "name": "search_drug_knowledge", "arguments": {"query": text}}
    return {"type": "final", "text": "这个问题我暂时拿不准，建议您咨询社区医生或药师。我也可以帮您查今天吃药安排、设置用药提醒。"}


def _image_intro(med: Medicine) -> str:
    return (
        f"我看到了，这是{med.name}，规格{med.spec or '未标注'}。{med.usage_dosage or ''}"
        f" 要注意：{med.precautions or '请按说明书服用'}。需要我帮您设置每天的吃药提醒吗？"
    )


def _knowledge_about_image(med: Medicine) -> str:
    return (
        f"这是{med.name}，规格{med.spec or '未标注'}。用法用量：{med.usage_dosage or '见说明书'}。"
        f"禁忌：{med.contraindications or '见说明书'}。注意事项：{med.precautions or '见说明书'}。"
        "具体请以说明书和医生、药师意见为准。"
    )