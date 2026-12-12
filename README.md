# 小阳灵子 · 老人用药提醒与药盒识别智能体

> 《智能体开发技术（Python + FastAPI 版）》期末考核项目  
> 技术栈：Python 3.10+ · FastAPI · SQLModel · OpenAI 兼容大模型（Function Calling + 多模态）· RAG 向量检索 · WebSocket · APScheduler · edge-tts · Web Speech API · MCP

「小阳灵子」取意“向阳守护、灵巧陪伴”：界面以米白为底，搭配淡金色清晨暖阳与淡蓝色，像清晨的暖阳一样温和清爽。**老人端**采用「顶部导航 + 今日流程条 + 三栏照护工作台」新布局：左栏今日服药时间轴、中栏对话区、右栏药盒识别与我的药箱；**家属端**采用「顶部品牌栏 + 深蓝指标区 + 三栏关怀工作台」：左栏老人档案与风险提醒、中栏 7 天节律与今日用药、右栏最近打卡动态。老人**拍一拍药盒**就能知道这是什么药、怎么吃、要注意什么；**说一句话**就能设置每天吃药提醒、完成服药打卡、查询今天该吃什么；到点通过 **WebSocket 实时推送 + 语音朗读**提醒服药，超时未打卡自动标记漏服并通知**家属端**看板。全程大字号、大按钮，老人也能轻松使用。

---

## 一、功能总览

| 模块 | 能力 | 对应实现 |
|---|---|---|
| 智能体对话 | 流式多轮对话、Function Calling 工具决策（8 个工具）、工具调用轨迹可视化 | `app/services/agent.py`、`tools.py`、`api/chat.py`（SSE） |
| 药盒识别（视觉） | 上传/拍摄药盒照片 → 多模态大模型结构化识别（药名/规格/用法/禁忌/注意事项/有效期）→ 入库 → 联动用药问答与提醒创建 → 过期预警 | `app/services/vision.py`、`api/vision.py` |
| 语音输入（ASR） | 浏览器 Web Speech API 实时识别，自动发送给智能体；后端提供 `/api/voice/transcribe`（云端 OpenAI 兼容 ASR / 本地 faster-whisper 均可插拔） | `app/static/js/app.js`、`app/services/asr.py` |
| 语音朗读（TTS） | edge-tts 神经网络音色合成 mp3 并缓存；失败自动降级浏览器 speechSynthesis；回答与提醒弹窗自动朗读 | `app/services/tts.py`、`api/voice.py` |
| 用药计划与提醒 | 服药计划 CRUD、今日日程、服药打卡、依从率统计；APScheduler 定时扫描 + WebSocket 实时推送 + 超时漏服告警 | `app/services/medication.py`、`scheduler.py`、`api/plans.py`、`logs.py` |
| RAG 知识库 | 6 篇老年人用药科普文档 → 切块 → 本地哈希向量 → 余弦检索，工具 `search_drug_knowledge` 与 `/api/knowledge/search` | `app/services/rag.py`、`knowledge/` |
| 家属端 | 远程查看老人今日日程、近 7 天依从率、近期打卡、在用计划与风险提醒，15 秒自动刷新 | `app/static/family.html`、`app/api/family.py` |
| 数据管理 | SQLModel 8 张表，完整增删改查，PBKDF2 密码哈希 + JWT Token 鉴权 | `app/models.py`、`app/core/security.py` |
| 联网搜索 | 工具 `search_web_info`（Bing / DuckDuckGo HTML 轻量解析，失败自动降级本地知识库） | `app/services/websearch.py` |
| MCP | 标准 MCP Server（stdio）以相同领域服务暴露 6 个工具，可接入任意 MCP 客户端 | `app/mcp_server.py` |

---

## 二、快速开始

### 1. 环境要求

- Python 3.10 及以上（开发环境 Python 3.13）
- 现代浏览器（推荐 Edge / Chrome，支持 Web Speech API 语音识别与语音播放）
- 可选：Node.js 无需；MySQL 可选（默认 SQLite）

### 2. 安装与启动

```bash
# 1) 进入项目目录并创建虚拟环境
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate

# 2) 安装依赖
pip install -r requirements.txt

# 3) 配置环境变量（不配置 Key 也可以直接运行，见下方「两种运行模式」）
copy .env.example .env   # Linux/macOS: cp .env.example .env

# 4) 启动
python run.py
# 或：uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

启动后访问：

| 地址 | 说明 |
|---|---|
| http://127.0.0.1:8000/ | 老人端三栏照护台（时间轴 + 语音对话 + 药盒识别 / 提醒弹窗） |
| http://127.0.0.1:8000/family | 家属端关怀工作台（档案 + 7 天节律 + 风险提醒 + 打卡动态） |
| http://127.0.0.1:8000/docs | Swagger 交互式 API 文档 |
| http://127.0.0.1:8000/api/health | 健康检查（返回当前 live/demo 模式） |

### 3. 演示账号（首次启动自动写入种子数据）

| 端 | 账号 | 密码 | 姓名 |
|---|---|---|---|
| 老人端 | `chen` | `123456` | 陈玉兰（78 岁） |
| 家属端 | `chenxm` | `123456` | 陈晓梅（女儿，已绑定陈玉兰） |

登录页提供「一键体验老人端」「进入家属端」按钮，无需手动输入。

### 4. 两种运行模式

| 模式 | 触发条件 | 行为 |
|---|---|---|
| **live 真实大模型模式** | `.env` 中配置 `LLM_API_KEY`（或 `DASHSCOPE_API_KEY`） | 调用 OpenAI 兼容接口：流式对话、Function Calling、多模态视觉识别；默认阿里云百炼 `qwen-plus` + `qwen-vl-plus`，也可切 DeepSeek / 智谱 / Ollama 等 |
| **demo 离线演示模式** | 未配置任何 Key（默认） | 使用 `MockLLM` 确定性决策器模拟「思考→选工具→看结果→回答」完整链路；药盒识别按样例图片文件名返回内置药品样例。无需联网即可完整演示全部业务流程（页面右上角会显示「离线演示模式」） |

> 两种模式共用同一套 API、数据库、工具、前端与测试，切换只改 `.env`，不改代码。真实模式调用失败时也会自动降级到离线回答，保证现场演示不中断。

### 5. 运行测试

```bash
python -m pytest -q          # 21 个用例：接口 / 服务 / WebSocket / 工具调用 / RAG
python scripts/smoke_test.py # 端到端冒烟（需先启动服务）
python scripts/reset_demo.py # 重置演示数据
```

### 6. 启动 MCP Server（可选加分项）

```bash
pip install -r requirements-mcp.txt
python -m app.mcp_server     # stdio 传输，工具：search_drug_knowledge / get_today_schedule / create_medication_plan ...
```

---

## 三、项目结构

```text
housework-db/
├── app/
│   ├── main.py               # FastAPI 入口：路由注册、静态资源、生命周期
│   ├── models.py             # SQLModel 数据表（8 张）
│   ├── schemas.py            # Pydantic 请求/响应模型
│   ├── mcp_server.py         # MCP Server（stdio）
│   ├── core/                 # config / database / security(JWT+PBKDF2)
│   ├── api/                  # auth / medicines / plans / logs / vision / voice / chat / knowledge / family / system
│   ├── services/             # agent / tools / llm / mock_brain / vision / rag / tts / asr / scheduler / ws / websearch / medication / seed
│   └── static/               # 老人端 index.html、家属端 family.html、css/js/img
├── knowledge/                # RAG 知识库（6 篇老年人用药科普文档）
├── scripts/                  # run 辅助、冒烟测试、重置数据、生成样例图
├── tests/                    # pytest 自动化测试
├── docs/
│   ├── proposal.md           # 选题与需求分析（含竞品/用户画像/商业模式）
│   ├── spec/spec.md          # SDD 规格说明书（用户故事 + Given-When-Then 验收标准）
│   ├── design/technical-design.md  # SDD 技术设计文档（架构/模块/数据模型/接口）
│   ├── tasks/tasks.md        # SDD 任务清单（与代码、提交一一对应）
│   ├── deployment.md         # 部署文档
│   ├── team.md               # 团队分工与协作流程
│   ├── demo-script.md        # 2 分钟演示脚本 + 5 分钟汇报讲稿
│   ├── defense-qa.md         # 答辩问答准备（20 题）
│   ├── git-history.md        # 提交历史与任务映射（自动生成）
│   ├── pr/                   # PR/MR 评审记录（5 份）
│   └── screenshots/          # 运行截图
├── ppt/                      # 5 分钟汇报 PPT（小阳灵子_汇报.pptx）
├── run.py                    # 一键启动入口
├── requirements.txt
├── .env.example
└── README.md
```

---

## 四、评分细则对照

| 评分项 | 本项目落点 |
|---|---|
| 选题价值·需求分析 | 居家养老用药安全真实痛点；`docs/proposal.md` 含功能列表、实现思路、技术选型、竞品分析、用户画像、商业模式 |
| SDD 规格说明书 | `docs/spec/spec.md`：14 条功能需求 + 9 个用户故事、26 条 Given-When-Then 验收标准 |
| SDD 技术设计 | `docs/design/technical-design.md`：mermaid 架构图、模块划分、ER 图与表结构、完整接口表、智能体时序图、需求追踪矩阵 |
| SDD 任务清单 | `docs/tasks/tasks.md`：T-01~T-19 任务状态、对应文件、对应提交类型；`docs/git-history.md` 映射 19 个任务与 5 次合并的提交哈希 |
| Git 仓库规范 | `.gitignore` 忽略 `.env`/`data/`/`__pycache__`；仓库内无任何密钥；`README.md` 完整 |
| 提交质量 | 24 次提交（19 个任务提交 + 5 次合并），按模块渐进提交，Conventional Commits + 任务编号，如 `feat(agent): 实现 Function Calling 推理循环 (T-09)` |
| 分支与协作 | `main` + 5 个 `feature/*` 分支，`--no-ff` 合并保留合并提交；`docs/pr/PR-001~005` 含评审意见与结论，`.github/pull_request_template.md` |
| 大模型对接 | `app/services/llm.py`：OpenAI 兼容流式输出、tool_calls 增量聚合、异常统一包装；前端 SSE 逐 token 渲染 |
| FastAPI 后端 | 25 组路径 / 32 个接口操作，Pydantic v2 参数校验、`HTTPException` 状态码规范、Swagger 文档 |
| 智能体核心技术 | Function Calling 8 工具 + 多步推理循环 + `AgentTrace` 轨迹落库；另提供标准 MCP Server |
| 语音输入与朗读 | Web Speech API 语音输入 + 后端 ASR 三级方案；edge-tts 朗读 + 缓存 + 浏览器降级；语音→对话→工具→TTS 全链路打通 |
| 图片/视频识别 | 药盒拍照 → 多模态视觉模型 → 结构化入库 → 联动用药问答/创建提醒/过期预警/语音播报（与业务深度融合） |
| 前端交互 | 老人端三栏照护台（时间轴 / 对话 / 药箱）+ 家属端三栏关怀工作台（档案圆环 / 7 天节律 / 打卡动态），语音按钮、相机上传、SSE 流式、工具调用气泡、提醒弹窗、米白 + 淡金 + 淡蓝适老化配色 |
| 数据库 | SQLModel 8 表 + SQLite（可切 MySQL/PyMySQL），全量 CRUD + 统计聚合 |
| 技术综合度 | RAG+向量库、WebSocket、联网搜索、定时任务、JWT 鉴权（5 项全覆盖） |
| 工程规范 | 分层清晰、中文注释、类型标注、`docs/deployment.md`、21 个自动化测试、冒烟脚本、`.env.example` |
| 创新性 | 离线演示模式（无 Key 可跑）、工具调用可视化轨迹、超时漏服→家属 WebSocket 告警、用药依从率周视图、MCP 双接入 |

---

## 五、重要说明

- 本项目为课程作业与技术演示，知识库内容与识别结果**仅供健康科普参考**，不能替代医生诊断与处方，具体用药请以药品说明书和医生、药师意见为准。
- 仓库中不包含任何真实 API Key；`data/`、`.env` 均在 `.gitignore` 中。样例药盒图片为虚构包装（`scripts/make_demo_images.py` 生成），仅用于演示。
- 详细文档见 `docs/` 目录，建议阅读顺序：`proposal.md` → `spec/spec.md` → `design/technical-design.md` → `tasks/tasks.md` → `demo-script.md` → `defense-qa.md`。
- 汇报材料：`ppt/小阳灵子_汇报.pptx`（13 页，含演讲者备注）；运行截图见 `docs/screenshots/`（12 张）；Git 提交映射与验证命令见 `docs/git-history.md`。