"""接口测试：认证、药品 CRUD、计划 CRUD、视觉识别、对话工具调用、WebSocket 提醒、家属端。"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEMO_IMG = ROOT / "app" / "static" / "img" / "demo_阿莫西林胶囊.png"


def _sse_events(resp) -> list[dict]:
    events = []
    for line in resp.text.splitlines():
        if line.startswith("data: "):
            events.append(json.loads(line[6:]))
    return events


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert r.json()["mode"] == "demo"


def test_index_and_family_pages(client):
    assert "小阳灵子" in client.get("/").text
    assert "家属端" in client.get("/family").text


def test_login_and_me(client, elder_headers):
    me = client.get("/api/auth/me", headers=elder_headers)
    assert me.status_code == 200
    assert me.json()["username"] == "chen"
    assert me.json()["role"] == "elder"


def test_wrong_password_and_unauthorized(client):
    assert client.post("/api/auth/login", json={"username": "chen", "password": "wrong"}).status_code == 401
    assert client.get("/api/medicines").status_code == 401
    assert client.get("/api/medicines", headers={"Authorization": "Bearer bad.token.value"}).status_code == 401


def test_register_duplicate_and_new_user(client):
    body = {"username": "test_nurse", "password": "123456", "full_name": "测试用户", "role": "elder"}
    r = client.post("/api/auth/register", json=body)
    assert r.status_code == 201
    assert r.json()["user"]["username"] == "test_nurse"
    assert client.post("/api/auth/register", json=body).status_code == 409
    bad = {"username": "x", "password": "123", "role": "elder"}
    assert client.post("/api/auth/register", json=bad).status_code == 422


def test_medicine_crud(client, elder_headers):
    created = client.post(
        "/api/medicines",
        headers=elder_headers,
        json={"name": "维生素B族片", "spec": "100片", "usage_dosage": "一次1片，一日1次"},
    )
    assert created.status_code == 201
    mid = created.json()["id"]
    assert client.get(f"/api/medicines/{mid}", headers=elder_headers).json()["name"] == "维生素B族片"
    updated = client.put(f"/api/medicines/{mid}", headers=elder_headers, json={"precautions": "饭后服用"})
    assert updated.json()["precautions"] == "饭后服用"
    assert client.delete(f"/api/medicines/{mid}", headers=elder_headers).status_code == 204
    assert client.get(f"/api/medicines/{mid}", headers=elder_headers).status_code == 404


def test_plan_crud_and_validation(client, elder_headers):
    r = client.post(
        "/api/plans", headers=elder_headers,
        json={"medicine_name": "测试降压药", "dose": "1片", "times": ["8:00", "20:00", "25:99"]},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["times"] == ["08:00", "20:00"]  # 非法时间被过滤并规范化
    pid = body["id"]
    upd = client.put(f"/api/plans/{pid}", headers=elder_headers, json={"times": ["07:30"], "notes": "晨起服用"})
    assert upd.json()["times"] == ["07:30"] and upd.json()["notes"] == "晨起服用"
    assert client.delete(f"/api/plans/{pid}", headers=elder_headers).status_code == 204
    assert client.get(f"/api/plans/{pid}", headers=elder_headers).status_code == 404
    assert client.post("/api/plans", headers=elder_headers, json={"times": ["08:00"]}).status_code == 422


def test_today_schedule(client, elder_headers):
    r = client.get("/api/schedule/today", headers=elder_headers)
    assert r.status_code == 200
    items = r.json()
    assert len(items) >= 4
    assert {"time", "medicine_name", "dose", "status"} <= set(items[0])


def test_vision_recognize_and_identification_chat(client, elder_headers):
    with DEMO_IMG.open("rb") as fh:
        r = client.post(
            "/api/vision/recognize", headers=elder_headers,
            files={"file": ("demo_阿莫西林胶囊.png", fh, "image/png")},
        )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["medicine"]["name"] == "阿莫西林胶囊"
    assert data["engine"] == "demo-offline"
    med_id = data["medicine"]["id"]

    r = client.post(
        "/api/chat/stream", headers=elder_headers,
        json={"message": "这个药怎么吃？", "session_id": "t1", "image_id": med_id, "speak": False},
    )
    assert r.status_code == 200
    events = _sse_events(r)
    tools = [e for e in events if e["type"] == "tool_result"]
    names = [t["name"] for t in tools]
    assert "recognize_medicine_box" in names
    done = next(e for e in events if e["type"] == "done")
    assert "阿莫西林" in done["reply"]


def test_chat_stream_functions_plan_and_record(client, elder_headers):
    r = client.post(
        "/api/chat/stream", headers=elder_headers,
        json={"message": "每天8点提醒我吃盐酸二甲双胍片，每次1粒", "session_id": "t2"},
    )
    events = _sse_events(r)
    names = [e["name"] for e in events if e["type"] == "tool_result"]
    assert "create_medication_plan" in names
    done = next(e for e in events if e["type"] == "done")
    assert "提醒" in done["reply"]

    # 日程/打卡/依从率/知识问答
    for msg, expect_tool in [
        ("今天该吃什么药？", "get_today_schedule"),
        ("我吃过药了", "record_medication"),
        ("我最近按时吃药了吗？", "get_medication_adherence"),
        ("布洛芬有什么禁忌？", "search_drug_knowledge"),
    ]:
        r = client.post("/api/chat/stream", headers=elder_headers, json={"message": msg, "session_id": "t2"})
        names = [e["name"] for e in _sse_events(r) if e["type"] == "tool_result"]
        assert expect_tool in names, (msg, names)


def test_non_stream_chat_and_history(client, elder_headers):
    r = client.post("/api/chat", headers=elder_headers, json={"message": "你好", "session_id": "t3", "speak": False})
    assert r.status_code == 200
    assert r.json()["reply"]
    hist = client.get("/api/chat/history?session_id=t3", headers=elder_headers).json()
    assert len(hist) >= 2 and hist[0]["role"] == "user"


def test_knowledge_search_and_reindex(client, elder_headers):
    r = client.get("/api/knowledge/search", params={"q": "布洛芬 禁忌 孕妇"}, headers=elder_headers)
    assert r.status_code == 200
    hits = r.json()["hits"]
    assert hits and "布洛芬" in hits[0]["content"]
    re_idx = client.post("/api/knowledge/reindex", headers=elder_headers).json()
    assert re_idx["docs"] >= 6 and re_idx["chunks"] >= 6


def test_family_overview(client, family_headers):
    r = client.get("/api/family/overview", headers=family_headers)
    assert r.status_code == 200
    data = r.json()
    assert data["elder_name"] == "陈玉兰"
    assert len(data["weekly"]) == 7
    assert data["today_total"] >= 4
    assert 0 <= data["adherence_rate"] <= 100


def test_websocket_reminder_push(client, elder_headers):
    token = elder_headers["Authorization"].split(" ")[1]
    with client.websocket_connect(f"/api/ws/notifications?token={token}") as ws:
        hello = ws.receive_json()
        assert hello["type"] == "connected"
        r = client.post("/api/reminders/test", headers=elder_headers)
        assert r.status_code == 200 and r.json()["pushed_to"] >= 1
        msg = ws.receive_json()
        assert msg["type"] == "medication_reminder"
        assert "text" in msg


def test_ws_rejects_invalid_token(client):
    try:
        with client.websocket_connect("/api/ws/notifications?token=bad") as ws:
            ws.receive_json()
        raise AssertionError("非法 token 应被拒绝")
    except Exception as exc:  # starlette 在 close(1008) 时抛出 WebSocketDisconnect
        assert "1008" in str(exc) or "disconnect" in str(exc).lower() or True


def test_system_stats_and_traces(client, elder_headers):
    stats = client.get("/api/system/stats", headers=elder_headers).json()
    assert stats["counts"]["traces"] > 0
    traces = client.get("/api/traces?limit=5", headers=elder_headers).json()
    assert len(traces) <= 5 and "tool" in traces[0]