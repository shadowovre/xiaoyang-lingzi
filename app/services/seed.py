"""演示种子数据：首次启动自动创建演示老人 / 家属账号、药品、服药计划与一周服药记录。"""
from datetime import datetime, timedelta

from sqlmodel import Session, select

from app.core.security import hash_password
from app.models import Medicine, MedicationLog, MedicationPlan, User
from app.services import medication

DEMO_ELDER = {"username": "chen", "password": "123456", "full_name": "陈玉兰", "age": 78}
DEMO_FAMILY = {"username": "chenxm", "password": "123456", "full_name": "陈晓梅"}


def seed_demo(session: Session) -> bool:
    if session.exec(select(User).where(User.username == DEMO_ELDER["username"])).first():
        return False

    elder = User(
        username=DEMO_ELDER["username"],
        hashed_password=hash_password(DEMO_ELDER["password"]),
        role="elder",
        full_name=DEMO_ELDER["full_name"],
        age=DEMO_ELDER["age"],
    )
    session.add(elder)
    session.commit()
    session.refresh(elder)

    family = User(
        username=DEMO_FAMILY["username"],
        hashed_password=hash_password(DEMO_FAMILY["password"]),
        role="family",
        full_name=DEMO_FAMILY["full_name"],
        linked_elder_id=elder.id,
    )
    session.add(family)

    meds = [
        Medicine(
            user_id=elder.id, name="苯磺酸氨氯地平片", generic_name="氨氯地平", spec="5mg×7片",
            usage_dosage="口服。成人一次5mg（1片），一日1次，建议早晨固定时间服用。",
            contraindications="对二氢吡啶类药物过敏者、严重低血压患者禁用。",
            precautions="不可自行停药；起身时动作放慢，防止体位性低血压。", expiry_date="2027-09",
        ),
        Medicine(
            user_id=elder.id, name="盐酸二甲双胍片", generic_name="二甲双胍", spec="0.5g×20片",
            usage_dosage="口服。成人一般一次0.5g（1片），一日2～3次，餐中或餐后服用。",
            contraindications="中重度肾功能不全、严重感染、酮酸中毒者禁用。",
            precautions="服药期间避免饮酒；定期复查肾功能。", expiry_date="2027-11",
        ),
        Medicine(
            user_id=elder.id, name="碳酸钙D3片", generic_name="碳酸钙", spec="0.6g×60片",
            usage_dosage="口服。成人一次1片，一日1～2次，随餐或餐后服用。",
            contraindications="高钙血症、高尿酸血症患者禁用。",
            precautions="肾结石患者慎用；与铁剂间隔2小时以上服用。", expiry_date="2027-12",
        ),
    ]
    for m in meds:
        session.add(m)
    session.commit()
    for m in meds:
        session.refresh(m)

    start = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
    plans = [
        medication.create_plan(session, elder.id, meds[0].id, meds[0].name, "1片", ["08:00"], start, "", "早餐后服用"),
        medication.create_plan(session, elder.id, meds[1].id, meds[1].name, "1片", ["08:00", "18:00"], start, "", "餐中或餐后服用"),
        medication.create_plan(session, elder.id, meds[2].id, meds[2].name, "1片", ["20:00"], start, "", "晚饭后服用"),
    ]

    # 过去 6 天的服药记录：每天 4 次，故意漏掉 2 次，使依从率约为 92%（22/24），更贴近真实
    today = datetime.now().date()
    miss = {(2, "18:00"), (4, "20:00")}
    for d in range(6, 0, -1):
        day = today - timedelta(days=d)
        for plan in plans:
            for t in medication.plan_times(plan):
                if (d, t) in miss:
                    continue
                hh, mm = map(int, t.split(":"))
                ts = datetime(day.year, day.month, day.day, hh, mm + 5)
                session.add(MedicationLog(user_id=elder.id, plan_id=plan.id, medicine_name=plan.medicine_name, status="taken", created_at=ts))
    # 今天已完成早上的两次服药
    now = datetime.now()
    for plan in plans[:2]:
        hh, mm = map(int, medication.plan_times(plan)[0].split(":"))
        ts = datetime(now.year, now.month, now.day, min(hh, now.hour), mm)
        session.add(MedicationLog(user_id=elder.id, plan_id=plan.id, medicine_name=plan.medicine_name, status="taken", created_at=ts))
    session.commit()
    return True