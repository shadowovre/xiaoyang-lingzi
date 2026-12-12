# 技术设计文档（Technical Design）

> 文档编号：SDD-DESIGN-001　版本：v1.3　状态：与代码实现一致  
> 对应规格：`docs/spec/spec.md` v1.3　对应任务：`docs/tasks/tasks.md`

---

## 1. 设计目标与原则

1. **规格驱动**：所有模块、接口、数据表均可追溯到规格中的 FR/US 编号（见 §13 追踪矩阵）。
2. **分层解耦**：`api`（协议层）→ `services`（领域层）→ `models`（数据层）；工具执行、MCP Server 复用领域服务，不重复实现业务。
3. **可降级**：大模型、TTS、ASR、联网搜索、视觉识别任意外部依赖不可用时，系统都给出确定性的降级路径，保证演示与主流程不崩溃。
4. **安全默认**：密钥只从环境变量读取；JWT 鉴权 + 资源归属校验；上传校验；密码加盐哈希。
5. **可测试**：服务无全局状态，依赖通过参数注入 Session，便于 pytest 直接调用。

---

## 2. 总体架构

```mermaid
flowchart TB
    subgraph Client["前端层（浏览器）"]
        Elder["老人端 index.html<br/>语音按钮 / 相机上传 / SSE 流式 / 提醒弹窗 / TTS 播放"]
        Family["家属端 family.html<br/>依从率 / 周柱状图 / 风险提醒"]
    end

    subgraph API["FastAPI 接口层 app/api"]
        Auth["auth 认证"]
        Chat["chat 对话 SSE + WebSocket"]
        VisionAPI["vision 药盒识别"]
        VoiceAPI["voice TTS / ASR"]
        BizAPI["medicines / plans / logs / knowledge / family / system"]
    end

    subgraph Agent["智能体核心 app/services"]
        LLM["llm.py<br/>OpenAI 兼容流式客户端"]
        AgentLoop["agent.py<br/>Function Calling 推理循环"]
        Tools["tools.py<br/>8 个工具 Schema + 执行器"]
        Mock["mock_brain.py<br/>离线演示决策器"]
    end

    subgraph Domain["领域服务"]
        RAG["rag.py 切块+哈希向量+检索"]
        Med["medication.py 计划/日程/打卡/依从率"]
        Vis["vision.py 多模态识别+过期预警"]
        TTS["tts.py edge-tts+缓存"]
        ASR["asr.py 云端/whisper"]
        Search["websearch.py 联网搜索"]
        Sched["scheduler.py APScheduler 扫描"]
        WS["ws.py WebSocket 连接池"]
    end

    subgraph Data["数据层"]
        DB[(SQLite / MySQL<br/>SQLModel 8 张表)]
        KB[/knowledge/*.md/]
        FS[/data/uploads · data/audio/]
    end

    subgraph Ext["外部服务（可降级）"]
        LLMAPI["大模型 API<br/>qwen-plus / qwen-vl-plus"]
        EdgeTTS["edge-tts"]
        Web["Bing / DuckDuckGo"]
    end

    Elder & Family -->|HTTP / SSE / WS| API
    Chat --> AgentLoop
    AgentLoop --> LLM & Tools & Mock
    LLM --> LLMAPI
    Tools --> RAG & Med & Search & Vis
    VisionAPI --> Vis
    Vis --> LLMAPI
    VoiceAPI --> TTS & ASR
    TTS --> EdgeTTS & FS
    Search --> Web
    Sched --> Med & WS
    Sched --> DB
    WS --> Elder
    API --> DB
    RAG --> KB & DB
    MCP["app/mcp_server.py<br/>MCP Server(stdio)"] --> RAG & Med
```

**一次典型请求的路径**：浏览器 `POST /api/chat/stream` → `api/chat.py`（JWT 鉴权、加载图片上下文）→ `agent.run_agent_stream` → `llm.stream_chat`（真实模型）或 `mock_brain.decide`（离线）→ `tools.execute_tool` → 领域服务/数据库 → 工具结果回填 → 模型继续生成 → SSE 逐 token 返回 → 前端渲染并调用 `/api/voice/tts` 朗读。

---

## 3. 模块划分

| 层次 | 文件 | 职责 | 关键对象 |
|---|---|---|---|
| 入口 | `app/main.py` | 创建 FastAPI 应用、注册路由与静态资源、生命周期（建表→种子→建索引→启动调度器） | `lifespan` |
| 配置 | `app/core/config.py` | 环境变量配置（pydantic-settings），`mode` 属性区分 live/demo | `Settings`、`settings` |
| 数据库 | `app/core/database.py` | 引擎、`init_db()`、`get_session()` 依赖 | `engine` |
| 安全 | `app/core/security.py` | PBKDF2 哈希/校验、JWT 签发/解析 | `hash_password`、`create_access_token` |
| 数据模型 | `app/models.py` | 8 张 SQLModel 表 | `User`、`Medicine`、`MedicationPlan`、`ReminderLog`、`MedicationLog`、`ChatMessage`、`KnowledgeChunk`、`AgentTrace` |
| 协议模型 | `app/schemas.py` | 请求/响应 Pydantic 模型 | `ChatRequest`、`VisionResponse`、`FamilyOverview` 等 |
| 协议层 | `app/api/*.py` | 路由、参数校验、鉴权依赖、状态码与异常 | 10 个 Router |
| 鉴权依赖 | `app/api/deps.py` | `get_current_user`、`get_owned_medicine`、`get_owned_plan` | — |
| 大模型 | `app/services/llm.py` | OpenAI 兼容流式对话、tool_calls 增量聚合、多模态调用、JSON 鲁棒解析 | `LLMClient`、`LLMError` |
| 智能体 | `app/services/agent.py` | 加载历史、推理循环、工具执行、轨迹落库、流式事件输出、失败降级 | `run_agent_stream`、`run_agent` |
| 工具 | `app/services/tools.py` | 系统提示词、8 个工具 Schema 与执行器 | `TOOL_SCHEMAS`、`execute_tool` |
| 离线决策 | `app/services/mock_brain.py` | 无 Key 时的意图识别、时间/剂量解析、工具选择、回答模板 | `decide` |
| 用药领域 | `app/services/medication.py` | 计划时间规范化、今日日程、打卡、依从率 | `today_schedule`、`record_medication`、`adherence` |
| 视觉 | `app/services/vision.py` | 多模态识别、字段归一化、离线样例库、入库与过期预警 | `recognize_and_save` |
| RAG | `app/services/rag.py` | Markdown 切块、哈希向量、余弦检索、索引重建 | `embed_text`、`search`、`reindex` |
| 语音 | `tts.py` / `asr.py` / `ws.py` / `websearch.py` | TTS 合成缓存、ASR 三级方案、连接池、联网搜索 | — |
| 调度 | `app/services/scheduler.py` | 每 20 秒扫描提醒、60 分钟漏服判定、测试推送 | `scan_reminders`、`trigger_test_reminder` |
| 种子 | `app/services/seed.py` | 首次启动写入演示账号、3 种药、3 个计划、近 6 天记录 | `seed_demo` |
| MCP | `app/mcp_server.py` | 标准 MCP 工具服务（stdio） | `mcp` |
| 前端 | `app/static/**` | 老人端、家属端、样式、`app.js`、`family.js` | — |

**依赖方向**：`api → services → models/core`；`services` 之间只通过函数调用与参数（Session）协作，无循环依赖；`mock_brain` 仅依赖 `medication` 常量与 models。

---

## 4. 数据模型

### 4.1 ER 图

```mermaid
erDiagram
    USERS ||--o{ MEDICINES : owns
    USERS ||--o{ MEDICATION_PLANS : has
    USERS ||--o{ MEDICATION_LOGS : records
    USERS ||--o{ REMINDER_LOGS : receives
    USERS ||--o{ CHAT_MESSAGES : chats
    USERS ||--o{ AGENT_TRACES : triggers
    USERS ||--o| USERS : "family.linked_elder_id → elder.id"
    MEDICINES ||--o{ MEDICATION_PLANS : referenced_by
    MEDICATION_PLANS ||--o{ REMINDER_LOGS : schedules
    MEDICATION_PLANS ||--o{ MEDICATION_LOGS : logs
```

### 4.2 表结构

**users 用户表**

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | int | PK, 自增 | 用户 ID |
| username | str | UNIQUE, INDEX, 2–32 位 | 登录账号 |
| hashed_password | str | NOT NULL | `pbkdf2_sha256$盐$摘要` |
| role | str | 默认 elder | `elder` / `family` |
| full_name | str | 默认空 | 姓名/称呼 |
| age | int? | 0–120 | 年龄（可选） |
| linked_elder_id | int? | FK→users.id | 家属绑定的老人 |
| created_at | datetime | 默认当前时间（naive 本地时间） | 创建时间 |

**medicines 药品表**

| 字段 | 类型 | 说明 |
|---|---|---|
| id | int PK | 药品 ID |
| user_id | int FK→users.id, INDEX | 归属用户 |
| name / generic_name / spec | str | 商品名 / 通用名 / 规格 |
| usage_dosage / contraindications / precautions | str | 用法用量 / 禁忌 / 注意事项 |
| expiry_date | str | 有效期 `YYYY-MM` |
| image_path | str | 上传图片相对地址 `/uploads/...` |
| source | str | `vision` 拍照识别 / `manual` 手动 / 种子 |
| raw_json | str | 视觉模型原始结构化结果（含识别引擎与简介） |
| created_at | datetime | 创建时间 |

**medication_plans 服药计划表**

| 字段 | 类型 | 说明 |
|---|---|---|
| id | int PK | 计划 ID |
| user_id | int FK, INDEX | 归属用户 |
| medicine_id | int? FK→medicines.id | 关联药品（可空，支持仅填药名） |
| medicine_name | str | 药名快照（列表展示免联表） |
| dose | str | 每次剂量，默认「1片」 |
| times | str(JSON) | 每日时间点数组，如 `["08:00","18:00"]` |
| start_date / end_date | str | 生效起止日期 `YYYY-MM-DD`，空表示不限 |
| notes | str | 备注（饭前/饭后等） |
| active | bool | 是否启用，默认 true |
| created_at | datetime | 创建时间 |

**reminder_logs 提醒记录表**

| 字段 | 类型 | 说明 |
|---|---|---|
| id | int PK | 提醒 ID |
| plan_id | int FK, INDEX | 所属计划 |
| user_id | int FK, INDEX | 接收用户 |
| remind_date | str, INDEX | 提醒日期 |
| remind_time | str | 提醒时间 `HH:MM` |
| status | str | `pending` / `taken` / `missed` / `skipped` |
| created_at / handled_at | datetime? | 创建 / 处理时间 |

**medication_logs 打卡记录表**

| 字段 | 类型 | 说明 |
|---|---|---|
| id | int PK | 记录 ID |
| user_id | int FK, INDEX | 用户 |
| plan_id | int? FK | 计划（可空） |
| medicine_name | str | 药名 |
| status | str | `taken` 已服用 / `skipped` 跳过 |
| note | str | 备注 |
| created_at | datetime | 打卡时间 |

**chat_messages 对话消息表**：`id, user_id(INDEX), session_id(INDEX), role(user/assistant), content, created_at`。

**knowledge_chunks 知识块表**：`id, doc_title, chunk_index, content, embedding(JSON 384 维向量), doc_hash`。

**agent_traces 工具轨迹表**：`id, user_id(INDEX), tool_name, arguments(JSON 文本), result(文本), created_at`。

> 说明：SQLModel 0.0.50 默认将 `datetime` 映射为带时区类型，本项目统一使用本地朴素时间，因此在字段上显式声明 `sa_type=DateTime(timezone=False)`，与 SQLite 的本地时间语义及提醒时间计算保持一致。

### 4.3 数据一致性约定

- 计划 `times` 统一经 `normalize_times` 规范化（补零、去重、排序、过滤非法值、空则回退 `["08:00"]`）。
- 打卡时同步更新当日最早的 `pending` 提醒记录为相同状态。
- 定时扫描创建提醒时，若该时段已有当日已服用记录，则直接记为 `taken` 且不推送（避免种子数据/手动打卡后重复提醒）。
- 视觉识别同名药品执行 upsert（更新而非插入），由 `(user_id, name)` 判重。

---

## 5. 接口定义

> 完整交互式文档见运行后的 `/docs`。所有接口前缀 `/api`，除标注「公开」外均需 `Authorization: Bearer <token>`。

### 5.1 认证

| 方法 | 路径 | 请求 | 响应 | 说明 |
|---|---|---|---|---|
| POST | `/api/auth/register` | `UserRegister{username,password,full_name,role,age?,linked_elder_username?}` | 201 `TokenOut{access_token,user}` | 注册并登录；用户名重复 409，绑定老人不存在 404 |
| POST | `/api/auth/login` | `UserLogin{username,password}` | `TokenOut` | JSON 登录；错误 401 |
| POST | `/api/auth/token` | OAuth2 表单 `username,password` | `TokenOut` | 供 Swagger Authorize 使用 |
| GET | `/api/auth/me` | — | `UserRead` | 当前用户 |
| GET | `/api/health` | 公开 | `{status,mode,llm_model,vision_model,tts_voice,version}` | 健康检查 |

### 5.2 药品 / 计划 / 记录

| 方法 | 路径 | 请求 | 响应 | 说明 |
|---|---|---|---|---|
| GET | `/api/medicines` | — | `MedicineRead[]` | 我的药品（倒序） |
| POST | `/api/medicines` | `MedicineCreate`（name 必填 1–64） | 201 `MedicineRead` | 手动新增 |
| GET | `/api/medicines/{id}` | — | `MedicineRead` | 不存在/非本人 404 |
| PUT | `/api/medicines/{id}` | `MedicineUpdate`（部分字段） | `MedicineRead` | 修改 |
| DELETE | `/api/medicines/{id}` | — | 204 | 删除 |
| GET | `/api/plans` | `?active=true/false` | `PlanRead[]`（times 为数组） | 我的计划 |
| POST | `/api/plans` | `PlanCreate{medicine_id?,medicine_name?,dose,times[],start_date?,end_date?,notes?}` | 201 `PlanRead` | 药名与 medicine_id 均空 422 |
| GET | `/api/plans/{id}` | — | `PlanRead` | 详情 |
| PUT | `/api/plans/{id}` | `PlanUpdate` | `PlanRead` | 修改（times 自动规范化） |
| DELETE | `/api/plans/{id}` | — | 204 | 删除 |
| GET | `/api/logs` | `?limit=30` | `MedicationLogRead[]` | 打卡记录 |
| POST | `/api/logs` | `MedicationLogCreate{plan_id?,medicine_name?,status:taken\|skipped,note?}` | 201 `MedicationLogRead` | 打卡并同步提醒状态 |
| GET | `/api/schedule/today` | — | `ScheduleItem[]` | 今日日程 |
| GET | `/api/adherence` | `?days=7` | `{days,due,taken,rate,weekly[]}` | 依从率 |

### 5.3 视觉 / 语音

| 方法 | 路径 | 请求 | 响应 | 说明 |
|---|---|---|---|---|
| POST | `/api/vision/recognize` | multipart `file`（图片 ≤8MB） | `VisionResponse{medicine,engine,is_new,warnings[],speak_text}` | 药盒识别并入库；415/400/413/422 |
| POST | `/api/voice/tts` | `TTSRequest{text(1–2000),voice?,rate?}` | `TTSResponse{audio_url,engine,cached}` | 合成/命中缓存；失败 503 |
| POST | `/api/voice/transcribe` | multipart `file`（录音） | `ASRResponse{text,engine}` | 三级 ASR；均不可用 503 |

### 5.4 对话与实时通知

| 方法 | 路径 | 请求 | 响应 | 说明 |
|---|---|---|---|---|
| POST | `/api/chat` | `ChatRequest{message,session_id?,image_id?,speak?}` | `ChatResponse{reply,session_id,mode,tool_trace[],audio_url?}` | 非流式 |
| POST | `/api/chat/stream` | 同上 | `text/event-stream` | 流式对话（主用） |
| GET | `/api/chat/history` | `?session_id=default&limit=30` | `[{id,role,content,created_at}]` | 历史消息 |
| WS | `/api/ws/notifications?token=<JWT>` | 文本 `ping`（保活） | 服务端 JSON 事件 | 实时提醒通道 |

**SSE 事件格式**（每条 `data: <JSON>\n\n`）：

| `type` | 字段 | 触发时机 |
|---|---|---|
| `token` | `content` | 模型/离线回复的增量文本 |
| `tool_start` | `name`, `arguments` | 开始执行某个工具（前端显示「正在调用工具」） |
| `tool_result` | `name`, `result`（截断 400 字） | 工具执行完成（前端标记完成） |
| `error` | `message` | 大模型异常或服务异常（前端 toast） |
| `done` | `reply`, `trace[]`, `mode`, `audio_url?` | 本轮结束；`speak=true` 时附带 TTS 地址 |

**WebSocket 服务端事件**：

| `type` | 字段 | 说明 |
|---|---|---|
| `connected` | `text` | 连接成功握手 |
| `pong` | — | 回应客户端 `ping` |
| `medication_reminder` | `reminder_id?`, `plan_id`, `medicine_name`, `dose`, `time`, `text` | 到点服药提醒（老人端弹窗 + 朗读） |
| `missed_alert` | `plan_id`, `medicine_name`, `time`, `text` | 超时漏服告警（老人端 + 家属端） |

### 5.5 知识库 / 家属端 / 系统

| 方法 | 路径 | 请求 | 响应 | 说明 |
|---|---|---|---|---|
| GET | `/api/knowledge/search` | `?q=&top_k=3` | `SearchResponse{query,hits[{doc_title,content,score}]}` | RAG 检索 |
| POST | `/api/knowledge/reindex` | — | `{docs,chunks}` | 重建索引 |
| GET | `/api/knowledge/docs` | — | `[{title,file,chars}]` | 文档列表 |
| GET | `/api/family/overview` | — | `FamilyOverview` | 家属看板（未绑定 400） |
| GET | `/api/system/stats` | — | `{mode,counts{},ws_online,traces[]}` | 运行统计 |
| GET | `/api/traces` | `?limit=20` | `[{id,tool,arguments,result,created_at}]` | 工具轨迹 |
| POST | `/api/reminders/test` | — | `{pushed_to,payload}` | 立即推送测试提醒（演示用） |

**状态码约定**：200 成功；201 创建；204 删除；400 参数语义错误；401 未认证/Token 失效；404 资源不存在或非本人；409 冲突；413 过大；415 类型不支持；422 Pydantic 校验失败；503 外部能力不可用（TTS/ASR）。

---

## 6. 智能体设计（核心）

### 6.1 系统提示词（`tools.SYSTEM_PROMPT`）

```text
你是「小阳灵子」，一位像暖阳一样耐心、细致、说话通俗的居家用药管家，服务对象主要是不太会操作手机的老年人。
1. 涉及药名、用法、禁忌、相互作用等事实时，必须先调用工具（recognize_medicine_box / search_drug_knowledge / search_web_info）核对，绝不凭空编造；
2. 设置提醒、查日程、打卡、查依从率必须调用对应工具完成，不要只口头答应；
3. 语气温和、句子短、少用术语，每次不超过 4 句话，适合语音朗读；不使用 Markdown 表格、代码块和 emoji；
4. 涉及剂量或禁忌时，在结尾轻声提醒「具体用药请以说明书和医生、药师意见为准」；
5. 用户上传药盒图片时，先调用 recognize_medicine_box 查看识别结果，再回答或创建提醒；
6. 遇到不确定或超出能力范围的问题，先说明「小阳灵子拿不准」，再建议咨询社区医生或药师，不夸大、不吓唬老人。
```

### 6.2 工具清单（Function Calling Schema）

| # | 工具名 | 入参（JSON Schema） | 作用 | 依赖 | 规格 |
|---|---|---|---|---|---|
| 1 | `recognize_medicine_box` | `{}` | 查看本轮上传药盒的识别结果（药名/规格/用法/禁忌/注意事项/有效期/警告） | 上下文 `image` | FR-03 |
| 2 | `search_drug_knowledge` | `{query: string}` | RAG 检索本地用药知识库 Top-3 | `rag.search` | FR-04 |
| 3 | `create_medication_plan` | `{medicine_id?: int, medicine_name?: string, dose?: string, times: string[], notes?: string}` | 创建服药计划并入库，供定时提醒 | `medication.create_plan` | FR-05 |
| 4 | `list_medication_plans` | `{}` | 查询生效中的服药计划 | `medication.active_plans` | FR-05 |
| 5 | `get_today_schedule` | `{}` | 今日日程与完成状态 | `medication.today_schedule` | FR-07 |
| 6 | `record_medication` | `{take: boolean, medicine_name?: string}` | 服药打卡（已服/跳过），同步提醒状态 | `medication.record_medication` | FR-07 |
| 7 | `get_medication_adherence` | `{days?: int=7}` | 近 N 天依从率与每日明细 | `medication.adherence` | FR-08 |
| 8 | `search_web_info` | `{query: string}` | 联网搜索公开信息，失败降级知识库 | `websearch.search_web` | FR-12 |

工具执行器统一签名：`async execute_tool(session, user_id, name, args, ctx) -> str`；任何异常都被捕获并返回「工具执行出错：…」，保证对话不中断。

### 6.3 推理循环（`agent.run_agent_stream`）

```text
输入: session, user_id, message, session_id, ctx{image?: Medicine, image_warnings?: []}
1. 读取最近 10 条历史消息；保存用户消息到 chat_messages
2. 若 llm.is_mock: 进入 _run_mock（规则决策器，事件协议与真实模式一致）
   否则进入 _run_live:
   messages = [system, *history, user(含图片提示)]
   for step in 1..4:
       calls = []
       async for ev in llm.stream_chat(messages, TOOL_SCHEMAS):
           token → yield {"type":"token"}
           tool_calls → calls
       if calls 为空: 结束循环
       messages += assistant(tool_calls=calls)
       for c in calls:
           args = json.loads(c.arguments)（容错为空 dict）
           yield tool_start
           result = await execute_tool(...)
           AgentTrace(tool_name, arguments, result) 落库
           yield tool_result
           messages += {"role":"tool","tool_call_id":c.id,"content":result}
   若抛出 LLMError: yield error 事件 → 降级 _run_mock 继续回答
3. 保存 assistant 回复；yield {"type":"done", reply, trace, mode}
```

- **为什么最多 4 步**：覆盖「识别图片 → 查知识库 → 建计划 → 总结」的最长链路，防止模型死循环。
- **图片上下文注入**：前端先调用 `/api/vision/recognize` 得到 `medicine_id`，对话时带上 `image_id`；后端加载该药品放入 `ctx`，并在用户消息末尾附加系统提示（含药品 ID 与名称），引导模型先调用 `recognize_medicine_box`。这样「视觉识别」与「Function Calling」真正联动，而不是两个孤立接口。

### 6.4 时序图：一次「拍照问药 + 设提醒」

```mermaid
sequenceDiagram
    autonumber
    participant U as 老人(浏览器)
    participant API as FastAPI
    participant V as vision.py
    participant M as 多模态大模型
    participant A as agent.py
    participant T as tools.py
    participant DB as 数据库
    participant TTS as tts.py

    U->>API: POST /api/vision/recognize (药盒照片)
    API->>V: recognize_and_save()
    V->>M: image_url(base64) + 结构化 JSON 提示词
    M-->>V: {name, spec, usage_dosage, contraindications, ...}
    V->>DB: upsert medicines (source=vision)
    V-->>U: VisionResponse(medicine, warnings, speak_text)
    U->>API: POST /api/chat/stream {message:"每天8点提醒我吃这个药", image_id}
    API->>A: run_agent_stream(ctx.image)
    A->>M: chat.completions(tools=8个工具, stream=true)
    M-->>A: tool_calls: recognize_medicine_box
    A->>T: execute_tool(recognize_medicine_box)
    T-->>A: 药品结构化摘要
    A-->>U: SSE tool_start / tool_result
    A->>M: 回填工具结果，继续推理
    M-->>A: tool_calls: create_medication_plan{medicine_id, times:["08:00"], dose:"1片"}
    A->>T: execute_tool(create_medication_plan)
    T->>DB: INSERT medication_plans
    T-->>A: 计划ID=4 ...
    A-->>U: SSE tool_result
    A->>M: 回填结果
    M-->>A: 流式回答 token...
    A-->>U: SSE token... → done{reply, audio_url}
    U->>TTS: 自动朗读(或随 done 返回 audio_url)
```

### 6.5 离线演示决策器（`mock_brain.py`）

当未配置 Key 时，`decide(session, user_id, message, ctx, called)` 按确定性优先级返回「调用某工具」或「最终回答」：

1. 存在图片且未识别 → `recognize_medicine_box`
2. 单步工具已完成 → 直接根据结果组织回答（`_compose`）
3. 提醒意图（提醒/闹钟/每天/定时/设个…）→ 解析剂量与时间 → `create_medication_plan`（找不到药则追问药名/引导拍照）
4. 打卡意图（吃了/吃过了/打卡 / 没吃/跳过）→ `record_medication`
5. 今日日程 / 依从率 / 药品清单 / 联网搜索 → 对应工具
6. 知识问答（怎么吃/禁忌/副作用/漏服/保存…）或带图片的提问 → `search_drug_knowledge`
7. 寒暄或兜底 → 自我介绍；其他未知问题先检索知识库再答

时间解析支持「早上 8 点」「晚上 8 点半」「一天三次→08:00/12:00/18:00」「早晚→08:00/20:00」；剂量解析正则提取「数字+片/粒/袋/支/毫升/mg」。规则与 `tests/test_services.py` 对齐。

### 6.6 MCP Server

`app/mcp_server.py` 使用官方 MCP SDK（兼容 1.x `FastMCP` 与 2.x `MCPServer`）以 stdio 暴露 6 个工具：`search_drug_knowledge`、`list_medication_plans`、`get_today_schedule`、`create_medication_plan`、`record_medication`、`get_medication_adherence`。工具函数直接调用 `rag` / `medication` 领域服务与数据库引擎，与 Web 端共享同一份数据。

---

## 7. 视觉识别设计

**流程**：上传校验（类型/大小/非空）→ 生成安全文件名存 `data/uploads/` → `vision.recognize_and_save`：

- **live 模式**：图片 base64 为 data URL 发送给 `LLM_VISION_MODEL`，提示词要求**只输出 JSON**（name、generic_name、spec、usage_dosage、contraindications、precautions、expiry_date、summary），缺字段留空不得编造；`parse_json_block` 兼容 ```json 代码块与前后解释文字。
- **demo 模式**：按原始文件名关键词匹配内置 6 种常见药样例（阿莫西林、布洛芬、二甲双胍、氨氯地平、碳酸钙、对乙酰氨基酚），未命中返回通用样例；`engine = demo-offline`。live 模式视觉调用失败时同样降级并在 `warnings` 中明确提示「视觉模型暂不可用，本次使用离线样例结果」。
- **入库**：按 `(user_id, name)` upsert，`source=vision`，`raw_json` 保存原始结构化结果。
- **过期预警**：解析 `YYYY-MM`，以当月 28 日近似月末；已过期为红色警告「已过期，请勿服用」，90 天内为「即将过期」。
- **业务融合**：识别结果即时用于 ①前端展示结构化卡片；②`speak_text` 语音播报；③自动发起带 `image_id` 的对话，由智能体调用 `recognize_medicine_box` 回答问题；④对话中可直接说「提醒我吃这个药」创建计划；⑤家属端看板展示临期/过期提醒。

---

## 8. 语音设计

### 8.1 语音输入（ASR）

| 优先级 | 方案 | 触发 | 说明 |
|---|---|---|---|
| 1 | 浏览器 Web Speech API | 前端 `initAsr()` 检测到 `SpeechRecognition / webkitSpeechRecognition` | 实时中间结果写入输入框，最终结果自动发送；零依赖、低延迟（Edge/Chrome 可用） |
| 2 | 云端 ASR | 浏览器不支持时 `MediaRecorder` 录音上传 `/api/voice/transcribe`，且配置了 `ASR_API_KEY` | OpenAI 兼容 `/audio/transcriptions`（如阿里云百炼 qwen-audio-asr） |
| 3 | 本地 faster-whisper | 同上，未配置云端 Key 但已安装 faster-whisper | CPU int8 推理，离线可用 |

全部不可用时接口返回 503 并提示改用 Edge/Chrome 或安装依赖；前端在语音提示栏展示后端返回的原因。识别出的文本统一走 `/api/chat/stream`，与键盘输入共用同一对话入口。

### 8.2 语音朗读（TTS）

- `/api/voice/tts` → `tts.synthesize(text, voice, rate)`：清洗 Markdown 符号 → 以 `sha1(voice|rate|text)` 命名 mp3 缓存到 `data/audio/` → 缓存命中直接返回 `cached=true`；否则调用 `edge_tts.Communicate.save()`（超时 20 秒）→ 返回 `/audio/{key}.mp3`。
- 前端 `speak(text)`：先请求接口播放 mp3；失败则 `browserSpeak(text)` 使用 `speechSynthesis` 中文朗读。
- 触发点：每条助手回答结束（`done.audio_url` 优先，否则请求合成）、药盒识别完成播报 `speak_text`、服药提醒弹窗播报 `payload.text`。
- 页面右上角「自动朗读」开关可随时关闭；新音频播放前自动暂停上一条。

---

## 9. RAG 设计

| 环节 | 设计 |
|---|---|
| 知识来源 | `knowledge/*.md` 6 篇：合理用药总则、常见慢性病用药、常见非处方药说明书摘要、药物相互作用与禁忌、漏服处理与依从性、过期药品与储存 |
| 切块 | `chunk_markdown`：按空行分段，累积至约 420 字为一块，超长段按 360 字窗口 + 60 字重叠滑动切分（当前 6 篇 → 9 块） |
| 向量化 | `embed_text`：中文单字 + 二元组 + 英文/数字词 → MD5 哈希到 384 维（带符号位降低冲突）→ 词频对数加权 → L2 归一化；纯 Python、离线、确定性 |
| 存储 | `knowledge_chunks` 表，`embedding` 列存 JSON 向量；`ensure_index` 在启动时为空则自动构建，`/api/knowledge/reindex` 可全量重建 |
| 检索 | 查询向量与全部知识块做余弦相似度，取 Top-3 且分数 > 0.02；返回文档标题、片段、分数 |
| 注入 | 工具 `search_drug_knowledge` 将命中片段以「【标题】内容」格式回填给大模型（live）或离线回答模板（demo） |
| 升级路径 | 向量字段与存储解耦，可替换为云端 Embedding 或 Chroma/FAISS，仅需改 `embed_text` 与 `search` 两处 |

---

## 10. 定时任务与实时通信

- **调度器**：`AsyncIOScheduler(timezone="Asia/Shanghai")`，随应用 `lifespan` 启动/关闭；任务 `scan_reminders` 每 `REMINDER_SCAN_INTERVAL`（默认 20）秒执行。
- **扫描逻辑**：遍历所有 `active=true` 且当日生效的计划 → 对每个时间点 `t ≤ 当前 HH:MM`：若当日无 `ReminderLog` → 判断该时段是否已有当日打卡：已有则直接写 `taken` 不推送；否则写 `pending` 并通过 `manager.send_to_user` 推送 `medication_reminder`。若已有 `pending` 且距应服时间 ≥60 分钟 → 更新为 `missed`，向老人推送漏服提醒并向 `linked_elder_id=老人ID` 的家属推送 `missed_alert`。
- **连接管理**：`ConnectionManager` 维护 `user_id → set[WebSocket]`，认证使用 query 参数 JWT（`/api/ws/notifications?token=...`），非法 Token 以 1008 关闭；发送失败自动摘除断开的连接；支持同一用户多端在线。
- **演示入口**：`POST /api/reminders/test` 立即向当前用户推送一条提醒，避免现场等待系统时间。

---

## 11. 安全设计

| 面向 | 措施 |
|---|---|
| 密码 | PBKDF2-HMAC-SHA256，随机 16 字节盐，12 万次迭代，`hmac.compare_digest` 定时安全比较 |
| Token | JWT HS256，含 `sub`（用户 ID）、`role`、`exp`、`iat`，默认 12 小时；前端存 `localStorage`，401 自动清除并回到登录页 |
| 越权 | `get_owned_medicine` / `get_owned_plan` / 家属绑定校验，统一 404/400，不泄露资源是否存在 |
| 输入 | Pydantic 字段长度/范围/正则校验；计划时间白名单正则；搜索查询长度限制；聊天消息 ≤2000 字 |
| 上传 | MIME 白名单、最大 8MB、文件名仅保留字母数字中文并截断 40 字、随机前缀存储，杜绝路径穿越 |
| 密钥 | `.env` 在 `.gitignore` 中，仓库只含 `.env.example`；日志不打印密钥与 Token |
| 注入 | 知识库检索结果作为低信任文本回填；模型不执行工具返回内容中的指令；工具参数经 JSON 解析与类型校验 |

---

## 12. 前端设计

- **技术**：原生 HTML5 + CSS3 + ES6，无构建工具；两个页面共用 `app.css`。
- **适老化与视觉**：正文 17–18px、气泡 18px、按钮与麦克风 56–64px 高；米白纸感底色 `#f6f3ea` + 暖阳淡金 `#c59a45` + 清透淡蓝 `#4c84b8`，搭配深海军蓝 `#1f3a4f`；老人端采用「顶部导航 + 今日流程条 + 三栏照护工作台」（`304px minmax(0,1fr) 320px`），家属端采用「顶部品牌栏 + 深蓝指标区 + 三栏关怀工作台」（`270px minmax(0,1fr) 292px`），960px 以下自动折叠为单栏。
- **老人端交互**：左栏为今日服药时间轴（`.timeline-item`，到点打卡 / 状态徽标），中栏为对话工作区（SSE `fetch + ReadableStream` 逐字渲染、快捷提问、语音麦克风、输入框），右栏为药盒识别入口与我的药箱；工具调用显示为气泡上方状态条（🔧 正在调用 → ✅ 已调用 + 名称 + 参数）；上传图片后展示结构化识别卡片并自动追问；WebSocket 重连（3 秒）；提醒弹窗大字号 + 「我已经吃了」一键打卡；麦克风录音脉冲动画；语音提示栏实时反馈识别状态。
- **家属端**：顶部深蓝英雄区展示核心指标；左栏为老人档案卡（头像、依从率圆环、今日完成 / 待办）与风险提醒；中栏为 7 天节律柱状图（<80% 标红）与今日时间轴、用药计划卡片；右栏为最近打卡动态；15 秒 `setInterval` 自动刷新。

---

## 13. 与规格的一致性追踪

| 规格需求 | 设计章节 | 实现文件 | 验证 |
|---|---|---|---|
| FR-01 | §5.1、§11 | `api/auth.py`、`core/security.py` | `test_register_duplicate_and_new_user`、`test_login_and_me` |
| FR-02 | §4.2、§5.2 | `api/medicines.py` | `test_medicine_crud` |
| FR-03 | §7、§5.3 | `services/vision.py`、`api/vision.py` | `test_vision_recognize_and_identification_chat` |
| FR-04 | §9、§6.2 | `services/rag.py`、`tools.py` | `test_knowledge_search_and_reindex` |
| FR-05 | §4.3、§5.2 | `api/plans.py`、`services/medication.py` | `test_plan_crud_and_validation` |
| FR-06 | §10、§5.4 | `services/scheduler.py`、`ws.py` | `test_websocket_reminder_push` |
| FR-07 | §5.2 | `api/logs.py`、`medication.py` | `test_today_schedule`、`test_chat_stream_functions_plan_and_record` |
| FR-08 | §5.2 | `medication.adherence` | `test_family_overview`、`test_chat_stream_functions_plan_and_record` |
| FR-09 | §10 | `scheduler._notify_missed` | 演示脚本步骤 5 + 代码评审 |
| FR-10 | §8 | `static/js/app.js`、`tts.py`、`asr.py` | 冒烟脚本 TTS 字节校验 + 页面演示 |
| FR-11 | §12、§5.5 | `api/family.py`、`family.html` | `test_family_overview` |
| FR-12 | §6.2 | `websearch.py`、`tools.py` | 降级路径异常处理 |
| FR-13 | §5.5 | `api/system.py`、`AgentTrace` | `test_system_stats_and_traces` |
| FR-14 | §6.6 | `mcp_server.py` | MCP stdio 客户端实测 6 工具 |

---

## 14. 关键设计决策与权衡

| 决策 | 备选方案 | 选择理由 |
|---|---|---|
| 本地哈希向量替代 Embedding API | 调用云端 embedding / Chroma | 知识库规模小，零成本零配置离线可用；接口抽象后易替换 |
| 扫描式定时提醒替代为每个计划注册 cron 任务 | `scheduler.add_job` 逐计划注册 | 扫描式对新增/修改/删除计划天然一致，重启幂等，代码简单 |
| SSE 而非 WebSocket 承载对话流 | WebSocket 双向 | SSE 与 FastAPI `StreamingResponse` 及浏览器 `fetch` 天然契合；WebSocket 专用于服务端主动提醒，职责清晰 |
| `times` 存 JSON 字符串 | 独立时间表 | 计划时间点数量少（1–5 个），单列存储避免联表，读取时规范化 |
| 离线 Mock 决策器而非直接报错 | 无 Key 时禁用对话 | 保证课堂演示环境可靠，同时与真实模式共用事件协议、工具与数据库 |
| 视觉先 REST 识别再进入对话 | 在对话中直接传图片给模型 | 识别结果可入库、可展示卡片、可被后续多轮复用；离线模式也易于演示 |