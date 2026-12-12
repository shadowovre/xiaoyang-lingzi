"""服务层单元测试：安全工具、RAG 向量检索、语音文本清洗、离线决策解析。"""
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.services import mock_brain, rag, tts


def test_password_hash_and_jwt():
    hashed = hash_password("123456")
    assert hashed != "123456" and hashed.startswith("pbkdf2_sha256$")
    assert verify_password("123456", hashed)
    assert not verify_password("654321", hashed)

    token = create_access_token("1", "elder")
    payload = decode_access_token(token)
    assert payload["sub"] == "1" and payload["role"] == "elder"
    assert decode_access_token(token + "x") is None


def test_embedding_and_cosine():
    a = rag.embed_text("布洛芬 孕妇 禁用")
    b = rag.embed_text("布洛芬缓释胶囊孕妇禁用")
    c = rag.embed_text("今天天气很好适合散步")
    assert len(a) == rag.DIM
    assert rag.cosine(a, b) > rag.cosine(a, c)
    assert abs(sum(x * x for x in a) - 1.0) < 0.01


def test_chunk_markdown():
    text = "# 标题\n\n第一段。\n\n第二段。" + "长" * 600
    chunks = rag.chunk_markdown(text, size=200, overlap=20)
    assert len(chunks) >= 3 and all(chunks)


def test_parse_times_and_dose():
    assert mock_brain.parse_times("每天早上8点提醒我") == ["08:00"]
    assert mock_brain.parse_times("一天三次") == ["08:00", "12:00", "18:00"]
    assert mock_brain.parse_times("晚上8点半提醒") == ["20:30"]
    assert mock_brain.parse_times("早上7点一次，晚上9点一次") == ["07:00", "21:00"]
    assert mock_brain.parse_dose("每次2粒") == "2粒"
    assert mock_brain.parse_dose("怎么吃") == "1片"


def test_tts_clean_text():
    cleaned = tts.clean_text("**你好**，# 标题\n\n请按时服药 `code`")
    assert "*" not in cleaned and "#" not in cleaned and "`" not in cleaned