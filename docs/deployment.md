# 部署文档

> 文档编号：DOC-DEPLOY-001　版本：v1.2　适用系统：Windows 10/11、Linux（Ubuntu 20.04+）、macOS

---

## 1. 环境要求

| 组件 | 最低版本 | 说明 |
|---|---|---|
| Python | 3.10（推荐 3.12/3.13） | 开发与测试环境为 Python 3.13.16 |
| 浏览器 | Edge / Chrome 最新版 | 语音输入依赖 Web Speech API；Firefox 将降级为后端 ASR / 手动输入 |
| 网络 | 可选 | live 模式与 edge-tts 需要外网；完全离线可运行 demo 模式 |
| 磁盘 | 约 200MB | 依赖与模型缓存（不含可选 faster-whisper 模型） |

---

## 2. 本地部署步骤（Windows）

```powershell
# 1) 进入项目目录
cd housework-db

# 2) 创建并激活虚拟环境
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 3) 安装依赖（清华镜像可选：-i https://pypi.tuna.tsinghua.edu.cn/simple）
pip install -r requirements.txt

# 4) 准备环境变量
copy .env.example .env
#   用记事本打开 .env，按需填写 LLM_API_KEY；不填则为离线演示模式

# 5) 启动
python run.py
#   或双击 start.bat（优先使用项目 .venv 或系统 Python 启动）
```

访问 `http://127.0.0.1:8000`。首次启动会自动创建 `data/app.db`，写入演示账号（老人端 `chen` / `123456` 陈玉兰，家属端 `chenxm` / `123456` 陈晓梅）、示例药品与近一周服药记录，并构建知识库向量索引。

## 3. Linux / macOS 部署

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python run.py
# 后台运行示例：
nohup python run.py > logs/app.log 2>&1 &
```

## 4. 环境变量说明（.env）

| 变量 | 默认值 | 说明 |
|---|---|---|
| `LLM_API_KEY` | 空 | 大模型 API Key；也兼容 `DASHSCOPE_API_KEY` / `Dashscope_API_Key`。**留空 = 离线演示模式** |
| `LLM_BASE_URL` | `https://dashscope.aliyuncs.com/compatible-mode/v1` | OpenAI 兼容服务地址 |
| `LLM_MODEL` | `qwen-plus` | 对话模型（需支持 Function Calling） |
| `LLM_VISION_MODEL` | `qwen-vl-plus` | 多模态视觉模型（需支持图片输入） |
| `TTS_VOICE` / `TTS_RATE` | `zh-CN-XiaoxiaoNeural` / `+0%` | edge-tts 音色与语速 |
| `ASR_API_KEY` / `ASR_MODEL` | 空 / `paraformer-realtime-v2` | 可选后端云端语音识别（OpenAI 兼容 `/audio/transcriptions`，如 `qwen-audio-asr`） |
| `DATABASE_URL` | `sqlite:///./data/app.db` | 数据库连接串；切换 MySQL 示例：`mysql+pymysql://user:pass@127.0.0.1:3306/pillbox?charset=utf8mb4` |
| `JWT_SECRET` | 开发默认值 | **生产环境必须改为 ≥32 位随机字符串** |
| `JWT_EXPIRE_MINUTES` | `720` | Token 有效期（分钟） |
| `REMINDER_SCAN_INTERVAL` | `20` | 定时提醒扫描间隔（秒） |
| `WEB_SEARCH_ENABLED` | `true` | 联网搜索开关 |

### 4.1 切换大模型示例

| 平台 | `LLM_BASE_URL` | `LLM_MODEL` | `LLM_VISION_MODEL` |
|---|---|---|---|
| 阿里云百炼（默认） | `https://dashscope.aliyuncs.com/compatible-mode/v1` | `qwen-plus` | `qwen-vl-plus` |
| DeepSeek | `https://api.deepseek.com` | `deepseek-chat` | 需另配视觉模型，否则视觉走离线样例 |
| 智谱 BigModel | `https://open.bigmodel.cn/api/paas/v4` | `glm-4-flash` 或支持工具调用的模型 | `glm-4v-flash` |
| 本地 Ollama | `http://localhost:11434/v1`（Key 任意填 `ollama`） | `qwen2.5:7b`（需支持 tools） | `qwen2.5vl:7b`（如已安装） |

> 切换后访问 `/api/health` 确认 `mode=live`，页面右上角徽标显示「大模型 · 模型名」。

### 4.2 切换 MySQL（PyMySQL）

```bash
pip install pymysql cryptography
# .env 中设置 DATABASE_URL=mysql+pymysql://user:password@127.0.0.1:3306/pillbox?charset=utf8mb4
python -c "from app.core.database import init_db; init_db()"
```

表结构由 SQLModel 自动创建，无需手写 DDL。

### 4.3 可选组件

```bash
# 本地离线语音识别（约 500MB 模型，首次运行自动下载）
pip install faster-whisper

# MCP Server
pip install -r requirements-mcp.txt
python -m app.mcp_server   # 由 MCP 客户端（如 Claude Desktop / Cursor）以 stdio 方式拉起
```

---

## 5. 验证部署

```bash
curl http://127.0.0.1:8000/api/health
# {"status":"ok","app":"小阳灵子","mode":"demo",...}

python scripts/smoke_test.py        # 端到端 12 步冒烟
python -m pytest -q                 # 21 个自动化测试（使用独立测试库，不影响演示数据）
python scripts/reset_demo.py        # 需要恢复初始演示数据时执行
```

浏览器检查清单：

1. 首页「一键体验老人端（陈奶奶）」→ 进入对话页；
2. 点击快捷问题「今天该吃什么药？」→ 看到工具调用条与流式回答，并自动朗读（需放开浏览器自动播放权限）；
3. 点击左侧「布洛芬」样例或「拍药盒 / 传照片」→ 看到识别卡片并自动追问；
4. 点击「模拟到点提醒推送」→ 弹出提醒并朗读 → 点击「我已经吃了」；
5. 退出后在登录页点击「进入家属端（女儿陈晓梅）」→ 查看看板与风险提醒。

---

## 6. 目录与持久化数据

| 路径 | 内容 | 是否入库 |
|---|---|---|
| `data/app.db` | SQLite 数据库（自动创建） | 否（.gitignore） |
| `data/uploads/` | 上传的药盒图片（运行时 ASR 临时文件用后即删） | 否 |
| `data/audio/` | TTS 缓存 mp3 | 否 |
| `.env` | 密钥配置 | 否（仅提交 `.env.example`） |

备份只需复制 `data/app.db`（以及需要保留的 `data/uploads`）；迁移时连同 `knowledge/` 一起复制即可。

---

## 7. 生产部署建议（可选）

- **进程**：`uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1`。注意：定时扫描与 WebSocket 连接池在单进程内，若要多 worker，应把调度器拆为独立进程并用 Redis Pub/Sub 广播提醒事件。
- **反向代理**：Nginx 代理时对 `/api/chat/stream` 关闭缓冲（`proxy_buffering off;`、`proxy_read_timeout 120s;`），并为 WebSocket 设置 `Upgrade`/`Connection` 头。
- **HTTPS**：浏览器麦克风与 Web Speech API 在非 `localhost` 域名下要求 HTTPS，正式部署请配置证书。
- **安全**：修改 `JWT_SECRET`；限制 CORS 来源；`data/uploads` 目录禁止执行脚本。

---

## 8. 常见问题（FAQ）

| 现象 | 原因 | 解决 |
|---|---|---|
| 页面显示「离线演示模式」，回答是模板式 | 未配置 `LLM_API_KEY` | 在 `.env` 填写 Key 并重启；或继续使用离线模式演示 |
| 点击麦克风提示「麦克风权限被拒绝」 | 浏览器未授权 | 地址栏左侧站点设置允许麦克风；使用 `http://127.0.0.1:8000` 或 HTTPS |
| 语音识别报 `network` / 无反应 | 浏览器语音服务不可用（如部分 Chromium 发行版、离线） | 改用 Edge / Chrome；或安装 faster-whisper / 配置 `ASR_API_KEY` |
| 没有自动朗读声音 | 浏览器禁止自动播放 / edge-tts 无网络 | 先点击页面任意位置；无网络时自动降级为系统语音；确认「自动朗读」开关开启 |
| TTS 接口返回 503 | 无法连接微软语音服务 | 检查网络；前端已自动降级 speechSynthesis |
| 收不到提醒弹窗 | WebSocket 未连接（代理/防火墙） | 查看页面右上角状态点；确认 `/api/ws/notifications` 可升级为 WebSocket |
| 启动报端口占用 | 8000 端口被占用 | `set PORT=8010 && python run.py` 或 `uvicorn app.main:app --port 8010` |
| MySQL 连接报驱动缺失 | 未安装驱动 | `pip install pymysql cryptography` |
| 想恢复初始演示数据 | 测试/演示产生脏数据 | `python scripts/reset_demo.py` |