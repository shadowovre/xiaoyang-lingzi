# 规格说明书（Specification）

> 文档编号：SDD-SPEC-001　版本：v1.3　状态：已与实现对齐  
> 项目：小阳灵子（老人用药提醒与药盒识别智能体）  
> 配套文档：技术设计 `docs/design/technical-design.md`、任务清单 `docs/tasks/tasks.md`

---

## 1. 概述

### 1.1 目标

为居家养老场景中的老年用户及其家属提供一个**可语音交互、可识别药盒、可定时提醒、可远程关怀**的用药管理智能体。系统以 Python + FastAPI 为后端基础，接入大模型（Function Calling + 多模态视觉），必须同时实现语音输入、语音朗读、图片识别、定时提醒与家属看板。

### 1.2 角色

| 角色 | 说明 | 权限 |
|---|---|---|
| 老人（elder） | 主要使用者 | 管理自己的药品、服药计划、对话、打卡；查看自己的日程与依从率 |
| 家属（family） | 关心老人的子女 | 注册时可绑定一位老人；查看被绑定老人的看板数据（只读） |
| 匿名用户 | 未登录 | 仅访问登录页、健康检查、注册/登录接口 |

所有业务接口除注册/登录/健康检查外，均需携带 `Authorization: Bearer <JWT>`；越权访问他人资源统一返回 404。

### 1.3 运行模式

| 模式 | 条件 | 规格要求 |
|---|---|---|
| live | 配置了 `LLM_API_KEY` | 调用 OpenAI 兼容大模型完成流式对话、Function Calling 与多模态识别 |
| demo | 未配置 Key | 仍须完整支持全部用例流程：由 `MockLLM` 模拟工具调用决策，药盒识别使用内置样例并明确标注引擎为 `demo-offline` |

---

## 2. 功能需求

| 编号 | 名称 | 优先级 | 需求描述 |
|---|---|---|---|
| FR-01 | 注册、登录与家属绑定 | P0 | 用户可用用户名（2–32 位）+ 密码（≥6 位）注册老人或家属账号；家属可填写老人用户名完成绑定；登录返回 JWT；`/api/auth/me` 返回当前用户信息。 |
| FR-02 | 药品管理 | P1 | 登录用户可新增、查询列表与详情、修改、删除自己的药品（名称必填，通用名/规格/用法/禁忌/注意事项/有效期可选）；删除返回 204。 |
| FR-03 | 药盒拍照识别 | P0 | 登录用户上传 JPG/PNG/WEBP/BMP 图片（≤8MB），系统调用多模态模型返回结构化字段：药名、通用名、规格、用法用量、禁忌、注意事项、有效期；同名药品更新而非重复插入；返回识别引擎、是否新增、过期/临期警告与可朗读文本。 |
| FR-04 | 用药知识问答（RAG） | P0 | 用户以自然语言询问用法用量、禁忌、相互作用、漏服处理、储存等问题，智能体调用 `search_drug_knowledge` 检索本地知识库（6 篇文档）并基于检索结果回答，不得凭空编造。 |
| FR-05 | 服药计划管理 | P0 | 用户可通过 REST 或对话创建服药计划（药品、每次剂量、每日 HH:MM 时间点列表、备注、起止日期）；时间点须合法（00:00–23:59），非法值过滤并规范化；支持修改、删除。 |
| FR-06 | 按时提醒推送 | P0 | 系统每 20 秒扫描一次生效中的计划；到计划时间点且当日尚无提醒记录时，生成提醒记录并通过 WebSocket 向该用户推送 `medication_reminder` 事件（含药名、剂量、时间、提醒文本）；已打卡的时段不得重复打扰。 |
| FR-07 | 今日日程与服药打卡 | P0 | 用户可查询今日全部时段（时间、药名、剂量、状态：已服用/待服用/已跳过/已漏服）；可对某计划打卡为已服用或跳过；打卡后同步更新当日提醒状态。 |
| FR-08 | 依从率统计 | P1 | 按最近 N 天（默认 7）统计应服次数、实服次数、依从率（实服/应服×100%，保留 1 位小数）与每日明细。 |
| FR-09 | 漏服识别与家属告警 | P1 | 到点提醒超过 60 分钟仍为待处理状态时，系统标记为 `missed`，向老人推送漏服提醒，并向所有绑定了该老人的家属推送 `missed_alert` 事件。 |
| FR-10 | 语音输入与语音朗读 | P0 | 老人端点击麦克风可用语音说话，识别文本进入对话并自动发送；语音识别优先使用浏览器 Web Speech API，后端提供 `/api/voice/transcribe`（云端 ASR 或 faster-whisper，均不可用返回 503 并给出提示）。智能体的每条回答与提醒弹窗均可自动朗读：`/api/voice/tts` 使用 edge-tts 返回可播放 mp3 地址并缓存；TTS 失败时前端降级为浏览器 speechSynthesis；朗读可开关。 |
| FR-11 | 家属端关怀看板 | P1 | 家属登录后查看被绑定老人的：今日完成/应服、近 7 天依从率、在用计划数、每日柱状图、今日日程、近期打卡记录、在用计划表、风险提醒列表；每 15 秒自动刷新。风险提醒包含：已过时未打卡、漏服记录、过期/临期药品、依从率低于 80%。 |
| FR-12 | 联网搜索补充 | P2 | 当用户问题超出本地知识库范围或明确要求联网时，智能体调用 `search_web_info` 检索公开信息；联网失败时自动降级到本地知识库。 |
| FR-13 | 运行观测与轨迹追踪 | P1 | 提供健康检查（模式、模型、音色）、当前用户数据统计、最近工具调用轨迹查询；每次工具调用（名称、参数、结果、时间）均落库 `agent_traces`。 |
| FR-14 | MCP 工具服务 | P2 | 提供 stdio 传输的 MCP Server，以标准协议暴露 6 个工具：知识检索、计划列表、今日日程、创建计划、服药打卡、依从率统计，与 Web 端复用同一领域服务。 |

---

## 3. 用户故事与验收标准（Given-When-Then）

> 每条验收标准均有对应自动化测试或演示脚本，映射见第 6 节追踪矩阵。

### US-01 账号与登录（FR-01）

**作为**家属，**我希望**注册并绑定老人账号，**以便**登录后直接查看老人的用药情况。

- **AC-01.1** Given 我提交合法的注册信息（role=family，linked_elder_username=chen）When 调用注册接口 Then 返回 201 与 JWT，且新用户 `linked_elder_id` 等于 chen 的用户 ID。
- **AC-01.2** Given 用户名已存在 When 再次注册 Then 返回 409。
- **AC-01.3** Given 未携带或携带无效 Token When 访问 `/api/medicines` Then 返回 401。
- **AC-01.4** Given 正确账号密码 When 登录 Then 返回 200 与 `access_token`，凭该 Token 调用 `/api/auth/me` 返回本人信息。

### US-02 药盒拍照识别（FR-03）

**作为**老人，**我希望**拍下药盒就能知道这是什么药、怎么吃、要注意什么，**以便**不用费力看说明书。

- **AC-02.1** Given 老人已登录 When 上传文件名为 `demo_阿莫西林胶囊.png` 的图片 Then 返回 200，`medicine.name = 阿莫西林胶囊`，包含规格、用法用量、禁忌、注意事项、有效期字段，`source = vision`。
- **AC-02.2** Given 上传的是文本文件 When 调用识别接口 Then 返回 415；文件为空返回 400；超过 8MB 返回 413。
- **AC-02.3** Given 同一用户再次上传同名药品 When 识别完成 Then 更新已有药品记录，`is_new = false`，不产生重复行。
- **AC-02.4** Given 药品有效期早于当前日期 When 识别完成 Then `warnings` 包含「已过期，请勿服用」；有效期在 90 天内包含「即将过期」。
- **AC-02.5** Given 未配置大模型 Key When 识别样例图片 Then `engine = demo-offline` 且返回完整结构化字段，页面明确展示识别引擎。

### US-03 药盒联动用药问答（FR-03、FR-04）

**作为**老人，**我希望**上传药盒后直接问「这个药怎么吃」，**以便**马上得到针对这个药的注意事项。

- **AC-03.1** Given 老人刚上传药盒得到药品 ID When 发送对话「这个药怎么吃？有什么要注意的？」并附带 `image_id` Then SSE 事件流中依次出现 `recognize_medicine_box` 与 `search_drug_knowledge` 的工具结果事件，最终 `done.reply` 含该药名称与用法/注意事项。
- **AC-03.2** Given 问题是「布洛芬有什么禁忌？」When 发送对话 Then 工具列表包含 `search_drug_knowledge`，回答内容来自知识库中「布洛芬缓释胶囊」条目（含孕妇禁用等禁忌信息）。
- **AC-03.3** Given 知识库被清空重建 When 调用 `/api/knowledge/reindex` Then 返回文档数 ≥6、知识块数 ≥6，随后再次检索仍能命中。

### US-04 语音设置服药提醒（FR-05、FR-06、FR-10）

**作为**老人，**我希望**说一句「每天 8 点提醒我吃降压药，每次 1 片」就能设好提醒，**以便**不用手动填表。

- **AC-04.1** Given 老人已登录且系统存在药品「盐酸二甲双胍片」When 发送「每天8点提醒我吃盐酸二甲双胍片，每次1粒」Then 工具列表包含 `create_medication_plan`，参数 `times=["08:00"]`、`dose="1粒"`；随后查询 `/api/plans?active=true` 能看到该计划。
- **AC-04.2** Given 老人说「晚上8点半提醒我」When 解析时间 Then 规范化为 `["20:30"]`；说「一天三次」→ `["08:00","12:00","18:00"]`（见 `tests/test_services.py`）。
- **AC-04.3** Given 计划包含非法时间「25:99」When 通过 REST 创建 Then 非法时间被过滤，仅保留合法时间；若全部非法则回退默认 `["08:00"]`。
- **AC-04.4** Given 当前时刻已到某计划时间点且该时段无提醒记录 When 定时扫描执行 Then 生成 `pending` 提醒并经 WebSocket 推送 `medication_reminder`；若该时段已有当日已服用记录 Then 直接记为已服用且不推送。

### US-05 到点提醒与一键打卡（FR-06、FR-07）

**作为**老人，**我希望**到点收到大字弹窗和语音提醒，吃完点一下「我已经吃了」即可，**以便**操作足够简单。

- **AC-05.1** Given 老人端页面已连接 WebSocket When 服务端推送 `medication_reminder` Then 页面弹出提醒弹窗，展示提醒文本并触发语音朗读。
- **AC-05.2** Given 提醒弹窗打开 When 点击「我已经吃了」Then 调用打卡接口成功，弹窗关闭，日程列表对应时段变为「已服用」。
- **AC-05.3** Given 老人说「我吃过药了」When 发送对话 Then 工具列表包含 `record_medication`（take=true），当日存在待服用时段时最早一个变为已服用。
- **AC-05.4** Given 服务重启且已存在当日打卡记录 When 定时扫描执行 Then 不会重复推送已打卡时段的提醒。

### US-06 今日日程与依从率（FR-07、FR-08）

**作为**老人/家属，**我希望**随时知道今天该吃什么、最近有没有按时吃，**以便**及时调整。

- **AC-06.1** Given 老人有 3 个生效计划（共 4 个时段）When 查询 `/api/schedule/today` Then 返回按时间排序的 4 条记录，字段含时间、药名、剂量、状态。
- **AC-06.2** Given 老人问「今天该吃什么药？」When 发送对话 Then 工具列表包含 `get_today_schedule`，回答逐条列出时间、药名、剂量与状态。
- **AC-06.3** Given 老人问「我最近按时吃药了吗？」When 发送对话 Then 工具列表包含 `get_medication_adherence`，回答含「近7天应服药 X 次、按时服用 Y 次、依从率 Z%」。
- **AC-06.4** Given 近 7 天每天有 4 个应服时段且实服 22 次 When 计算依从率 Then 结果约 78.6%，且 `weekly` 长度为 7。

### US-07 语音输入与朗读（FR-10）

**作为**不识字的老人，**我希望**用嘴说、用耳朵听，**以便**也能独立使用。

- **AC-07.1** Given 使用支持 Web Speech API 的浏览器 When 点击麦克风并说出「今天该吃什么药」Then 输入框实时显示识别文字，识别结束后自动发送并收到回答。
- **AC-07.2** Given 浏览器不支持 Web Speech API When 点击麦克风录音结束 Then 前端调用 `/api/voice/transcribe` 上传录音；若后端不可用返回 503 且提示改用 Edge/Chrome。
- **AC-07.3** Given 对话完成且「自动朗读」开启 When 收到回答 Then 调用 `/api/voice/tts` 得到 mp3 地址并播放；若 TTS 返回 503 Then 前端自动使用 speechSynthesis 朗读。
- **AC-07.4** Given 相同文本重复请求 TTS When 音频已缓存 Then 响应 `cached = true` 且不重复调用外部服务。

### US-08 家属远程关怀（FR-09、FR-11）

**作为**异地工作的子女，**我希望**打开看板就知道母亲今天吃药了没有、有没有风险，**以便**及时打电话关心。

- **AC-08.1** Given 家属已绑定老人 When 请求 `/api/family/overview` Then 返回老人姓名、今日完成/应服、近 7 天依从率、7 天每日明细、今日日程、近期打卡、在用计划与风险提醒列表。
- **AC-08.2** Given 今日某时段已过点仍为待服用 When 请求看板 Then `alerts` 包含「今日 HH:MM 的 X 尚未打卡，可能漏服」。
- **AC-08.3** Given 某药品有效期在 90 天内或已过期 When 请求看板 Then `alerts` 包含对应的临期/过期提醒。
- **AC-08.4** Given 老人某提醒超过 60 分钟未处理 When 定时扫描执行 Then 提醒状态变为 `missed`，老人与绑定家属的 WebSocket 均收到告警事件。
- **AC-08.5** Given 家属账号未绑定任何老人 When 请求看板 Then 返回 400 与明确提示。

### US-09 工具调用可追溯（FR-13）

**作为**答辩评委/开发者，**我希望**看到每次对话调用了哪些工具、参数与结果，**以便**验证智能体的真实决策过程。

- **AC-09.1** Given 完成任意一次触发工具的对话 When 请求 `/api/traces` Then 返回按时间倒序的工具轨迹（tool、arguments、result、created_at）。
- **AC-09.2** Given 对话正在流式输出 When 前端收到 `tool_start` / `tool_result` 事件 Then 对话气泡上方实时显示工具名称、参数与完成状态。

---

## 4. 非功能需求（可测试项）

| 编号 | 类别 | 指标 |
|---|---|---|
| NFR-01 | 安全 | 密码库中不存明文（PBKDF2-SHA256，12 万次迭代 + 随机盐）；仓库中无真实密钥（`.env` 被忽略，仅提供 `.env.example`） |
| NFR-02 | 安全 | 上传图片仅允许 JPG/PNG/WEBP/BMP 且 ≤8MB；存储文件名经清洗防路径穿越 |
| NFR-03 | 健壮性 | 大模型调用异常、TTS 不可用、联网失败、ASR 不可用均有明确降级或提示，不产生 500 崩溃 |
| NFR-04 | 性能 | 离线模式单轮流式对话 < 2s；知识库检索 < 50ms |
| NFR-05 | 可测试 | 自动化测试 `pytest` 全部通过（21 个用例） |
| NFR-06 | 可维护 | 分层目录、中文文档字符串与关键注释；配置全部来自环境变量 |

---

## 5. 数据实体（概览）

> 详细字段、类型与索引见技术设计文档 §4。

`User`（用户）、`Medicine`（药品）、`MedicationPlan`（服药计划）、`ReminderLog`（提醒记录）、`MedicationLog`（打卡记录）、`ChatMessage`（对话消息）、`KnowledgeChunk`（知识块与向量）、`AgentTrace`（工具调用轨迹）。

---

## 6. 需求追踪矩阵

| 需求 | 实现位置 | 验证用例 |
|---|---|---|
| FR-01 | `app/api/auth.py`、`app/core/security.py` | `test_register_duplicate_and_new_user`、`test_login_and_me`、`test_wrong_password_and_unauthorized` |
| FR-02 | `app/api/medicines.py` | `test_medicine_crud` |
| FR-03 | `app/api/vision.py`、`app/services/vision.py` | `test_vision_recognize_and_identification_chat`、`test_vision_recognize_and_identification_chat`（AC-02.1/02.5） |
| FR-04 | `app/services/rag.py`、`tools.py`、`api/knowledge.py` | `test_knowledge_search_and_reindex`、`test_chat_stream_functions_plan_and_record` |
| FR-05 | `app/api/plans.py`、`app/services/medication.py` | `test_plan_crud_and_validation`、`test_chat_stream_functions_plan_and_record` |
| FR-06 | `app/services/scheduler.py`、`app/services/ws.py` | `test_websocket_reminder_push` |
| FR-07 | `app/api/logs.py`、`app/services/medication.py` | `test_today_schedule`、`test_chat_stream_functions_plan_and_record` |
| FR-08 | `app/services/medication.py::adherence` | `test_chat_stream_functions_plan_and_record`、`test_family_overview` |
| FR-09 | `app/services/scheduler.py::_notify_missed` | 代码评审 + 演示脚本步骤 5 |
| FR-10 | `app/static/js/app.js`、`app/services/tts.py`、`asr.py`、`api/voice.py` | 端到端冒烟脚本（TTS 真实合成校验字节数）、页面演示 |
| FR-11 | `app/api/family.py`、`app/static/family.html` | `test_family_overview` |
| FR-12 | `app/services/websearch.py`、`tools.py::search_web_info` | 工具降级路径由 `execute_tool` 异常处理覆盖 |
| FR-13 | `app/api/system.py`、`AgentTrace` | `test_system_stats_and_traces` |
| FR-14 | `app/mcp_server.py` | 手动验证：MCP stdio 客户端列出 6 个工具并成功调用 |

---

## 7. 变更记录（规格与实现的同步痕迹）

| 版本 | 日期 | 变更内容 | 原因 |
|---|---|---|---|
| v1.0 | 2026-12-15 | 初稿：FR-01~FR-14、US-01~US-09 验收标准 | 需求分析完成 |
| v1.1 | 2026-12-16 | 明确 demo 离线演示模式为正式需求（§1.3、AC-02.5） | 课堂演示环境可能无网络/无 Key |
| v1.2 | 2026-12-16 | FR-06 增加「已打卡时段不得重复推送」（AC-04.4、AC-05.4） | 联调发现种子数据/手动打卡后定时扫描会重复提醒，已在 `scheduler.scan_reminders` 修复并补规格 |
| v1.3 | 2026-12-16 | 新增 FR-14 MCP 工具服务（US 对应技术加分项） | 扩展标准化工具接入能力，复用领域服务 |