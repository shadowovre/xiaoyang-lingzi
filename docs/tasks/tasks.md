# 任务清单与实施跟踪（Tasks）

> 文档编号：SDD-TASKS-001　版本：v1.3　最后更新：2026-12-16  
> 说明：任务编号 T-01～T-19 与 Git 提交一一对应（提交信息均带任务编号），`docs/git-history.md` 记录每次提交的 hash 与变更文件。状态：`[x]` 已完成并验证。

---

## 1. 任务分解

### 阶段一：工程基础与核心后端（负责人 A）

| 编号 | 任务 | 产出文件 | 关联需求 | 提交信息 | 状态 |
|---|---|---|---|---|---|
| T-01 | 初始化仓库：忽略规则、依赖清单、环境变量模板、启动入口 | `.gitignore`、`requirements.txt`、`.env.example`、`run.py`、`start.bat` | NFR-01 | `chore: 初始化项目仓库与工程基础配置 (T-01)` | [x] |
| T-02 | 全局配置、数据库引擎、安全工具（PBKDF2 + JWT） | `app/core/config.py`、`database.py`、`security.py` | FR-01、NFR-01 | `feat(core): 实现配置中心、数据库引擎与安全工具 (T-02)` | [x] |
| T-03 | 数据模型与接口模型设计 | `app/models.py`、`app/schemas.py` | §5 数据实体 | `feat(models): 设计 SQLModel 数据表与 Pydantic 模型 (T-03)` | [x] |
| T-04 | 注册、登录（JSON / OAuth2 表单）、当前用户、鉴权依赖 | `app/api/__init__.py`、`deps.py`、`auth.py` | FR-01 | `feat(auth): 实现注册登录与 JWT 鉴权依赖 (T-04)` | [x] |
| T-05 | 药品、服药计划、打卡记录、日程与依从率接口 | `app/api/medicines.py`、`plans.py`、`logs.py` | FR-02、FR-05、FR-07、FR-08 | `feat(api): 实现药品/计划/打卡 CRUD 与日程接口 (T-05)` | [x] |

### 阶段二：智能体核心（负责人 A）

| 编号 | 任务 | 产出文件 | 关联需求 | 提交信息 | 状态 |
|---|---|---|---|---|---|
| T-06 | OpenAI 兼容大模型客户端：流式输出、tool_calls 聚合、视觉调用、JSON 解析 | `app/services/llm.py` | FR-03、FR-04、FR-05 | `feat(llm): 对接 OpenAI 兼容大模型流式接口 (T-06)` | [x] |
| T-07 | 用药知识库 6 篇文档 + 切块 + 本地向量检索 + 联网搜索 | `knowledge/*.md`、`app/services/rag.py`、`websearch.py` | FR-04、FR-12 | `feat(rag): 构建用药知识库与本地向量检索 (T-07)` | [x] |
| T-08 | 用药领域服务（计划/日程/打卡/依从率）与 8 个 Function Calling 工具 | `app/services/medication.py`、`tools.py` | FR-04、FR-05、FR-07、FR-08、FR-12 | `feat(tools): 实现领域服务与 Function Calling 工具集 (T-08)` | [x] |
| T-09 | 智能体推理循环、SSE 对话接口、离线演示决策器、知识库/轨迹接口 | `app/services/agent.py`、`mock_brain.py`、`app/api/chat.py`、`knowledge.py` | FR-03～FR-05、FR-13 | `feat(agent): 实现 Function Calling 推理循环与离线演示模式 (T-09)` | [x] |
| T-10 | 标准 MCP Server（stdio，6 工具） | `app/mcp_server.py`、`requirements-mcp.txt` | FR-14 | `feat(mcp): 以标准 MCP 协议暴露核心工具 (T-10)` | [x] |

### 阶段三：语音、视觉与提醒（负责人 B）

| 编号 | 任务 | 产出文件 | 关联需求 | 提交信息 | 状态 |
|---|---|---|---|---|---|
| T-11 | 药盒多模态识别、离线样例库、结构化入库、过期预警、样例图片与 Logo | `app/services/vision.py`、`app/api/vision.py`、`scripts/make_demo_images.py`、`app/static/img/*` | FR-03 | `feat(vision): 实现药盒拍照识别与过期预警 (T-11)` | [x] |
| T-12 | TTS 合成缓存与三级 ASR 方案 | `app/services/tts.py`、`asr.py`、`app/api/voice.py` | FR-10 | `feat(voice): 接入 edge-tts 朗读与三级语音识别 (T-12)` | [x] |
| T-13 | 定时提醒扫描、WebSocket 推送、漏服告警、家属看板与系统统计接口 | `app/services/ws.py`、`scheduler.py`、`app/api/family.py`、`system.py` | FR-06、FR-09、FR-11、FR-13 | `feat(reminder): 实现定时提醒、WebSocket 推送与家属告警 (T-13)` | [x] |

### 阶段四：前端与工程化（负责人 B 主导，A 评审）

| 编号 | 任务 | 产出文件 | 关联需求 | 提交信息 | 状态 |
|---|---|---|---|---|---|
| T-14 | 应用入口与老人端页面：适老化样式、SSE 流式、语音输入、TTS 播放、药盒上传、提醒弹窗、种子数据 | `app/main.py`、`app/services/seed.py`、`app/static/index.html`、`css/app.css`、`js/app.js` | FR-10、FR-11、NFR-01 | `feat(frontend): 完成适老化老人端与实时提醒交互 (T-14)` | [x] |
| T-15 | 家属端关怀看板页面 | `app/static/family.html`、`js/family.js` | FR-11 | `feat(frontend): 实现家属端用药关怀看板 (T-15)` | [x] |
| T-16 | 自动化测试（21 例）与端到端冒烟、数据重置脚本 | `tests/*`、`scripts/smoke_test.py`、`scripts/reset_demo.py` | NFR-05 | `test: 补充自动化测试与端到端冒烟脚本 (T-16)` | [x] |
| T-17 | SDD 文档：选题分析、规格说明书、技术设计、任务清单、部署、分工、演示讲稿、答辩准备、PR 模板、README | `docs/**`、`.github/pull_request_template.md`、`README.md` | 全部 | `docs: 编写 SDD 文档与项目说明 (T-17)` | [x] |
| T-18 | 运行截图、PR 评审记录、5 分钟汇报 PPT | `docs/screenshots/*`、`docs/pr/*`、`ppt/*.pptx`、`scripts/build_ppt.py` | 汇报与答辩 | `docs(ppt): 添加汇报 PPT、运行截图与 PR 评审记录 (T-18)` | [x] |
| T-19 | 提交历史映射与文档终校 | `docs/git-history.md`、`docs/tasks/tasks.md`、`scripts/build_git_history.py` | 过程追溯 | `docs: 生成提交历史映射并终校文档 (T-19)` | [x] |

---

## 2. 实施跟踪：开发过程中发现的问题与同步变更

> 以下记录真实开发/联调过程中发现的问题、修复提交与同步更新的规格条款，体现「规格—设计—任务—代码」的双向同步。

| 日期 | 发现的问题 | 处理 | 同步更新 |
|---|---|---|---|
| 2026-12-16 | SQLModel 0.0.50 默认要求带时区 datetime，SQLite 种子写入报 `Datetime values must have timezone information` | 模型中显式 `sa_type=DateTime(timezone=False)` 统一本地朴素时间 | 设计文档 §4.2 说明 |
| 2026-12-16 | 离线决策器在「拍照 + 设提醒」多步场景中回答阶段错调用了知识检索；「我吃过药了」未识别；「按时吃药了吗」被误判为设提醒 | 调整 `mock_brain.decide`：单步工具完成后直接收束、扩充打卡关键词、将「按时」从提醒关键词改为「按时提醒」 | 补充 `tests/test_services.py::test_parse_times_and_dose` |
| 2026-12-16 | 种子数据/手动打卡后，定时扫描仍对已服药时段重复推送提醒并错误标记漏服 | `scheduler.scan_reminders` 创建提醒前检查当日已服记录，已服则直接写 `taken` 不推送 | 规格 v1.2 新增 AC-04.4、AC-05.4；设计 §10、§4.3 |
| 2026-12-16 | `POST /api/medicines` 因 `source` 字段重复传参报 500 | 改由接口层显式设置 `source="manual"` | 无需改规格，测试 `test_medicine_crud` 覆盖 |
| 2026-12-16 | 设计阶段原计划仅 Function Calling；评审认为可进一步展示标准化工具接入 | 新增独立 MCP Server 复用领域服务 | 规格 v1.3 新增 FR-14；设计 §6.6；任务 T-10 |
| 2026-12-16 | 演示环境可能无网络或未配置 Key | 将离线演示模式上升为正式规格（不只是开发兜底） | 规格 v1.1 §1.3、AC-02.5；设计 §6.5 |

---

## 3. 完成度自检

| 检查项 | 结果 |
|---|---|
| `python -m pytest -q` | 21 passed |
| `python scripts/smoke_test.py` | 12 步主链路全部通过（登录→日程→对话→工具→视觉→建计划→打卡→依从率→TTS→家属端→统计） |
| 规格 FR-01～FR-14 | 全部有实现与验证（追踪矩阵见规格 §6、设计 §13） |
| 否决项核查 | 智能体（Function Calling + MCP）✓；语音输入/朗读 ✓；图片识别与业务融合 ✓；真实 Git 提交历史 ✓；SDD 文档完整且与实现一致 ✓；可现场演示且有离线兜底 ✓ |