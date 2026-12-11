"""视觉识别服务：药盒拍照 -> 多模态大模型结构化识别 -> 入库 -> 供智能体/提醒业务使用。

无 API Key 时为「离线演示模式」：按示例图片文件名匹配内置药品样例，
保证课堂演示流程完整；真实识别请在 .env 配置 LLM_API_KEY 与 LLM_VISION_MODEL。
"""
from __future__ import annotations

import base64
import json
import re
from datetime import date, datetime

from sqlmodel import Session, select

from app.core.config import settings
from app.models import Medicine
from app.services.llm import LLMError, llm, parse_json_block

VISION_PROMPT = """你是一名药师助手，请识别图片中的药品包装盒，并只输出一个 JSON 对象，不要输出其他文字。
字段要求：
{
  "name": "药品商品名（中文）",
  "generic_name": "通用名",
  "spec": "规格，如 0.25g×24粒",
  "usage_dosage": "用法用量（简明）",
  "contraindications": "禁忌（简明）",
  "precautions": "注意事项（简明）",
  "expiry_date": "有效期，格式 YYYY-MM，看不清则留空",
  "summary": "一句话通俗说明这个药是治什么的"
}
看不清的字段请留空字符串，不要编造。"""

DEMO_LIBRARY: list[dict] = [
    {
        "keywords": ["阿莫西林", "amoxicillin", "amox"],
        "name": "阿莫西林胶囊",
        "generic_name": "阿莫西林",
        "spec": "0.25g×24粒",
        "usage_dosage": "口服。成人一次0.5g（2粒），每6～8小时1次，一日剂量不超过4g。",
        "contraindications": "青霉素过敏者禁用；传染性单核细胞增多症患者禁用。",
        "precautions": "处方药，须遵医嘱使用；用药前确认无青霉素过敏史；疗程内不要自行停药。",
        "expiry_date": "2027-06",
        "summary": "青霉素类抗生素，用于敏感菌引起的呼吸道、泌尿道等感染。",
    },
    {
        "keywords": ["布洛芬", "芬必得", "ibuprofen"],
        "name": "布洛芬缓释胶囊",
        "generic_name": "布洛芬",
        "spec": "0.3g×20粒",
        "usage_dosage": "口服。成人一次1粒，一日2次（早晚各一次），整粒吞服。",
        "contraindications": "孕妇及哺乳期妇女禁用；活动性消化道溃疡、严重心衰、严重肝肾功能不全者禁用。",
        "precautions": "餐后服用减少胃部刺激；不要与含解热镇痛成分的感冒药同服；止痛不超过5天。",
        "expiry_date": "2027-03",
        "summary": "解热镇痛药，用于缓解头痛、关节痛、牙痛及发热。",
    },
    {
        "keywords": ["二甲双胍", "metformin", "格华止"],
        "name": "盐酸二甲双胍片",
        "generic_name": "二甲双胍",
        "spec": "0.5g×20片",
        "usage_dosage": "口服。成人一般一次0.5g，一日2～3次，餐中或餐后服用，遵医嘱调整。",
        "contraindications": "中重度肾功能不全、严重感染、酮酸中毒者禁用。",
        "precautions": "服药期间避免饮酒；定期复查肾功能；做造影检查前需告知医生。",
        "expiry_date": "2026-11",
        "summary": "降糖药，用于2型糖尿病患者的血糖控制。",
    },
    {
        "keywords": ["氨氯地平", "络活喜", "降压", "amlodipine"],
        "name": "苯磺酸氨氯地平片",
        "generic_name": "氨氯地平",
        "spec": "5mg×7片",
        "usage_dosage": "口服。成人一次5mg（1片），一日1次，建议早晨固定时间服用。",
        "contraindications": "对二氢吡啶类药物过敏者、严重低血压患者禁用。",
        "precautions": "不可自行停药；起身时动作放慢，防止体位性低血压；脚踝水肿明显时及时就医。",
        "expiry_date": "2027-09",
        "summary": "降压药，用于高血压和心绞痛的治疗。",
    },
    {
        "keywords": ["钙", "calcium", "碳酸钙", "迪巧"],
        "name": "碳酸钙D3片",
        "generic_name": "碳酸钙",
        "spec": "0.6g×60片",
        "usage_dosage": "口服。成人一次1片，一日1～2次，随餐或餐后服用。",
        "contraindications": "高钙血症、高尿酸血症患者禁用。",
        "precautions": "肾结石患者慎用；与铁剂、左甲状腺素间隔2小时以上服用。",
        "expiry_date": "2027-12",
        "summary": "补钙药，用于预防和治疗骨质疏松。",
    },
    {
        "keywords": ["对乙酰氨基酚", "扑热息痛", "泰诺", "感冒", "paracetamol"],
        "name": "对乙酰氨基酚片",
        "generic_name": "对乙酰氨基酚",
        "spec": "0.5g×12片",
        "usage_dosage": "口服。成人一次1片，间隔4～6小时可重复，24小时内不超过4次。",
        "contraindications": "严重肝肾功能不全者禁用；对本品过敏者禁用。",
        "precautions": "严禁超量服用，过量可致严重肝损伤；服药期间不得饮酒。",
        "expiry_date": "2027-01",
        "summary": "解热镇痛药，用于感冒发热及轻中度疼痛。",
    },
]
DEFAULT_DEMO = {
    "name": "维生素C片",
    "generic_name": "维生素C",
    "spec": "0.1g×100片",
    "usage_dosage": "口服。成人一次1片，一日3次。",
    "contraindications": "对本品过敏者禁用。",
    "precautions": "不宜长期过量服用；每日补充请遵医嘱或说明书。",
    "expiry_date": "2027-08",
    "summary": "维生素类非处方药，用于预防维生素C缺乏。",
}


def _expiry_warnings(expiry: str) -> list[str]:
    if not expiry:
        return []
    m = re.match(r"(\d{4})[-年/.]?(\d{1,2})", expiry.strip())
    if not m:
        return []
    year, month = int(m.group(1)), int(m.group(2))
    try:
        exp = date(year, month, 28)  # 以当月月末近似
    except ValueError:
        return []
    today = datetime.now().date()
    days = (exp - today).days
    if days < 0:
        return [f"该药品有效期至 {year}-{month:02d}，已过期，请勿服用"]
    if days < 90:
        return [f"该药品将于 {year}-{month:02d} 过期，仅剩约 {days} 天，请注意"]
    return []


def _demo_recognize(filename: str) -> dict:
    low = (filename or "").lower()
    for item in DEMO_LIBRARY:
        if any(k.lower() in low for k in item["keywords"]):
            return {k: v for k, v in item.items() if k != "keywords"}
    return dict(DEFAULT_DEMO)


def _normalize(data: dict) -> dict:
    keys = ["name", "generic_name", "spec", "usage_dosage", "contraindications", "precautions", "expiry_date", "summary"]
    out = {k: str(data.get(k) or "").strip() for k in keys}
    out["name"] = out["name"] or out["generic_name"] or "未识别药品"
    return out


async def recognize_and_save(
    session: Session, user_id: int, image_path: str, filename: str, image_bytes: bytes | None = None, mime: str = "image/jpeg"
) -> dict:
    """返回 {medicine, engine, is_new, warnings, speak_text}。"""
    if not llm.is_mock and image_bytes:
        b64 = base64.b64encode(image_bytes).decode()
        try:
            raw = await llm.analyze_image(b64, mime, VISION_PROMPT)
            data = _normalize(parse_json_block(raw))
            engine = f"vision:{settings.llm_vision_model}"
        except (LLMError, ValueError) as exc:
            # 真实模型失败时降级离线样例，保证演示不中断，并在 warnings 中提示
            data = _normalize(_demo_recognize(filename))
            engine = "demo-offline-fallback"
            data["_fallback_reason"] = str(exc)[:80]
    else:
        data = _normalize(_demo_recognize(filename))
        engine = "demo-offline"

    summary = data.pop("summary", "")
    fallback_reason = data.pop("_fallback_reason", "")
    existing = session.exec(
        select(Medicine).where(Medicine.user_id == user_id, Medicine.name == data["name"])
    ).first()
    is_new = existing is None
    med = existing or Medicine(user_id=user_id, name=data["name"])
    med.generic_name = data["generic_name"]
    med.spec = data["spec"]
    med.usage_dosage = data["usage_dosage"]
    med.contraindications = data["contraindications"]
    med.precautions = data["precautions"]
    med.expiry_date = data["expiry_date"]
    med.image_path = image_path
    med.source = "vision"
    med.raw_json = json.dumps({**data, "summary": summary, "engine": engine}, ensure_ascii=False)
    session.add(med)
    session.commit()
    session.refresh(med)

    warnings = _expiry_warnings(data["expiry_date"])
    if fallback_reason:
        warnings.append("视觉模型暂不可用，本次使用离线样例结果，请以实物说明书为准")
    speak = f"识别到{med.name}，规格{med.spec or '未知'}。{summary or med.usage_dosage}"
    return {"medicine": med, "engine": engine, "is_new": is_new, "warnings": warnings, "speak_text": speak[:200]}


def medicine_summary(med: Medicine) -> str:
    """供智能体工具返回的紧凑文本。"""
    raw = {}
    try:
        raw = json.loads(med.raw_json or "{}")
    except json.JSONDecodeError:
        pass
    return (
        f"药品ID={med.id}，名称={med.name}，通用名={med.generic_name}，规格={med.spec}，"
        f"用法用量={med.usage_dosage}，禁忌={med.contraindications}，注意事项={med.precautions}，"
        f"有效期={med.expiry_date}，简介={raw.get('summary', '')}"
    )