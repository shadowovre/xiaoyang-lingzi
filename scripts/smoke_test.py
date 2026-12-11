"""端到端冒烟脚本：启动服务后运行，覆盖登录、对话流式、工具调用、视觉识别、语音、家属端等主链路。

用法：python scripts/smoke_test.py [base_url]
"""
import json
import sys
from pathlib import Path

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8000"
ROOT = Path(__file__).resolve().parents[1]


def login(c: httpx.Client, username: str, password: str = "123456") -> dict:
    r = c.post("/api/auth/login", json={"username": username, "password": password})
    r.raise_for_status()
    data = r.json()
    c.headers["Authorization"] = "Bearer " + data["access_token"]
    return data


def chat_stream(c: httpx.Client, message: str, image_id: int | None = None) -> tuple[str, list]:
    events = []
    with c.stream(
        "POST", "/api/chat/stream", json={"message": message, "session_id": "smoke", "image_id": image_id, "speak": False}
    ) as r:
        r.raise_for_status()
        for line in r.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    done = next((e for e in events if e["type"] == "done"), {})
    return done.get("reply", ""), [e for e in events if e["type"] == "tool_result"]


def main() -> None:
    with httpx.Client(base_url=BASE, timeout=60) as c:
        h = c.get("/api/health").json()
        print("1) health:", h["status"], "mode=", h["mode"])

        data = login(c, "chen")
        print("2) login elder:", data["user"]["full_name"], "token len", len(data["access_token"]))

        sched = c.get("/api/schedule/today").json()
        print("3) today schedule:", [(s["time"], s["medicine_name"], s["status"]) for s in sched])

        reply, tools = chat_stream(c, "今天该吃什么药？")
        print("4) chat[今天该吃什么药] ->", reply[:60], "| tools:", [t["name"] for t in tools])
        assert "get_today_schedule" in [t["name"] for t in tools]

        # 药盒识别（离线样例）
        img = ROOT / "app" / "static" / "img" / "demo_阿莫西林胶囊.png"
        with img.open("rb") as fh:
            vr = c.post("/api/vision/recognize", files={"file": ("demo_阿莫西林胶囊.png", fh, "image/png")})
        vr.raise_for_status()
        v = vr.json()
        med = v["medicine"]
        print("5) vision:", med["name"], med["spec"], "engine=", v["engine"], "warnings=", v["warnings"])

        reply, tools = chat_stream(c, "这个药怎么吃？有什么要注意的？", image_id=med["id"])
        print("6) chat[图片问答] ->", reply[:70], "| tools:", [t["name"] for t in tools])
        assert "recognize_medicine_box" in [t["name"] for t in tools]

        reply, tools = chat_stream(c, "每天8点提醒我吃这个药，每次2粒", image_id=med["id"])
        print("7) chat[创建提醒] ->", reply[:80], "| tools:", [t["name"] for t in tools])
        assert "create_medication_plan" in [t["name"] for t in tools]

        plans = c.get("/api/plans?active=true").json()
        print("   plans count:", len(plans), "latest:", plans[0]["medicine_name"], plans[0]["times"])

        reply, tools = chat_stream(c, "我吃过药了")
        print("8) chat[打卡] ->", reply[:60], "| tools:", [t["name"] for t in tools])

        reply, tools = chat_stream(c, "我最近按时吃药了吗？")
        print("9) chat[依从率] ->", reply[:70], "| tools:", [t["name"] for t in tools])

        r = c.post("/api/voice/tts", json={"text": "陈奶奶，该吃降压药啦。"})
        if r.status_code == 200:
            audio = r.json()["audio_url"]
            head = c.get(audio)
            print("10) tts:", audio, "engine=", r.json()["engine"], "bytes=", len(head.content))
        else:
            print("10) tts unavailable:", r.status_code, r.text[:80])

        fam = httpx.Client(base_url=BASE, timeout=30)
        login(fam, "chenxm")
        ov = fam.get("/api/family/overview").json()
        print("11) family overview:", ov["elder_name"], "today", ov["today_taken"], "/", ov["today_total"],
              "rate", ov["adherence_rate"], "alerts", len(ov["alerts"]))
        stats = c.get("/api/system/stats").json()
        print("12) stats:", stats["counts"], "traces:", [t["tool"] for t in stats["traces"][:5]])
        print("SMOKE OK")


if __name__ == "__main__":
    main()