# 答辩问答准备（Defense Q&A）

> 文档编号：DOC-QA-001　版本：v1.3　共 20 题，按「技术原理 / 代码细节 / 规格一致性 / 过程追溯 / 开放题」分类  
> 每题标注主答人与依据位置，答辩前两人交叉熟悉。

---

## 一、技术原理

**Q1. 你们的智能体和直接调用大模型问答有什么本质区别？（主答：A）**  
区别在于「模型自主决策 + 工具执行 + 结果回填」的闭环。`app/services/agent.py` 中 `_run_live` 是一个最多 4 轮的循环：每轮把 `TOOL_SCHEMAS`（8 个工具）传给模型，模型返回 `tool_calls` 后由 `execute_tool` 真正读写数据库/知识库，再把结果作为 `role=tool` 的消息回填，模型基于事实继续推理或直接回答。比如问「今天该吃什么药」，模型必须调用 `get_today_schedule` 查询数据库，不能凭空编造。每次调用都落库 `agent_traces`。

**Q2. Function Calling 的流式响应是怎么拼出工具调用的？（主答：A）**  
`app/services/llm.py::stream_chat` 中，OpenAI 流式返回的 `delta.tool_calls` 是分片的：按 `tc.index` 建槽位，`tc.id` 取一次，`function.name` 与 `function.arguments` 逐片字符串累加；流结束后若槽位非空，产出 `{"type":"tool_calls","calls":[...]}` 事件。文本 `delta.content` 则立即以 `token` 事件透传给 API 层，经 SSE 推给前端。

**Q3. RAG 是怎么实现的？为什么不用向量数据库？（主答：A）**  
`knowledge/*.md` 按空行分段累积约 420 字切块，超长段滑动窗口切分；`embed_text` 对中文单字、二元组和英文数字词做 MD5 哈希映射到 384 维带符号向量，再做词频对数加权与 L2 归一化；向量以 JSON 存在 `knowledge_chunks` 表；检索时计算查询向量与全部知识块的余弦相似度取 Top-3。知识库只有 9 个块，本地向量完全够用、零成本、离线可复现。表结构把向量列与检索函数解耦，后续换成云端 Embedding 或 Chroma 只需改两个函数。

**Q4. 没有配置 API Key 的时候怎么演示？这算不算造假？（主答：A）**  
不算。系统有两种明确标识的模式：`/api/health` 返回 `mode`，页面右上角显示「离线演示模式」，识别卡片显示引擎 `demo-offline`。离线模式使用 `mock_brain.py` 的规则决策器，它走完全相同的工具 Schema、`execute_tool`、数据库写入和 SSE 事件协议，只是「选择工具」由规则而非大模型完成；它也会真实创建计划、真实打卡、真实查库。配置 `LLM_API_KEY` 后同一套代码切换为真实大模型，前端、工具、数据完全不变。

**Q5. 定时提醒是怎么做到不重复、不漏的？（主答：B）**  
`app/services/scheduler.py::scan_reminders` 每 20 秒扫描所有启用且当日生效的计划，对每个 `t <= 当前时间` 的时段查询 `(plan_id, 日期, 时间)` 的 `reminder_logs`：没有记录时，先检查当日该计划是否已有足够数量的已服打卡（已服则直接写 `taken`，不推送），否则写 `pending` 并推送 WebSocket；已有 `pending` 且超过应服时间 60 分钟则标记 `missed`，同时推送给老人和绑定家属。因为以数据库唯一组合为幂等键，服务重启、多次扫描都不会重复提醒。

**Q6. WebSocket 是怎么做用户隔离和断线处理的？（主答：B）**  
`ws.py::ConnectionManager` 维护 `user_id -> set[WebSocket]` 的字典。连接 `/api/ws/notifications?token=JWT` 时先校验 Token，非法直接以 1008 关闭；推送时只遍历目标用户的连接集合；发送异常说明连接已断开，立即从集合移除。同一用户多端登录各自独立；前端 `onclose` 后 3 秒自动重连。

**Q7. 语音识别和 TTS 分别怎么实现？断网怎么办？（主答：B）**  
ASR 三级：浏览器 Web Speech API（前端 `initAsr`，实时中间结果 + 最终结果自动发送）→ 后端 `/api/voice/transcribe` 云端 OpenAI 兼容转写（配置 `ASR_API_KEY`）→ 本地 faster-whisper。都不行时后端 503 并提示。TTS：`/api/voice/tts` 用 edge-tts 合成 mp3，按 `sha1(voice|rate|text)` 缓存到 `data/audio`，命中直接返回；失败时前端 `speak()` catch 后调用 `browserSpeak()` 用 speechSynthesis 朗读，所以断网也能出声。

**Q8. 多模态药盒识别为什么能保证结构化输出？离线怎么处理？（主答：B）**  
提示词明确要求「只输出一个 JSON 对象」并给出 8 个字段和留空规则；后端 `parse_json_block` 兼容 ```json 代码块和前后解释文字，截取第一个 `{` 到最后一个 `}` 解析；字段做归一化，缺 name 回退通用名。离线模式按上传原始文件名关键词匹配 6 种内置样例并标注 `demo-offline`；live 模式调用失败时也会降级并在 `warnings` 里明确告诉用户「本次使用离线样例结果，请以实物说明书为准」。

---

## 二、代码细节

**Q9. 为什么模型里时间字段要写 `sa_type=DateTime(timezone=False)`？（主答：A）**  
SQLModel 0.0.50 默认把 `datetime` 映射成带时区的 UTCDateTime，写入本地朴素时间会抛 `Datetime values must have timezone information`。我们的提醒时间都是本地时间，因此显式使用无时区 DateTime 列，保证 SQLite 读写与 `datetime.now()` 比较一致；这个问题和修复已记录在 tasks.md 的实施跟踪里。

**Q10. 用户 A 能不能通过改 URL 里的 ID 看到用户 B 的药品或计划？（主答：A）**  
不能。`app/api/deps.py` 中 `get_owned_medicine` / `get_owned_plan` 除主键查询外还校验 `user_id == 当前登录用户 id`，不属于本人一律 404，不暴露资源是否存在；列表接口都带 `where(user_id == ...)`；家属看板只能查看 `linked_elder_id` 绑定的老人。测试 `test_medicine_crud`、`test_plan_crud_and_validation` 覆盖了删除后再查返回 404。

**Q11. 打卡接口的 `record_medication` 做了哪几件事？（主答：A）**  
`app/services/medication.py::record_medication`：①根据 `plan_id` 或模糊药名找到归属用户的计划；②插入 `medication_logs`；③如果找到计划，把当日该计划最早一条 `pending` 的 `reminder_logs` 更新为本次状态并记录 `handled_at`。`today_schedule` 计算状态时优先取提醒记录状态，否则按当日已服次数推断，所以打卡后左侧日程立即变「已服用」。

**Q12. `mock_brain.decide` 是怎么判断意图和解析时间的？（主答：A）**  
按确定性优先级：图片未识别→识别工具；单步工具已完成→直接收束回答；提醒关键词→解析剂量与时间后建计划；打卡关键词→record；今日/依从率/清单/联网→对应工具；知识类关键词或带图提问→检索；寒暄兜底。`parse_times` 用正则匹配「早上/晚上 + 数字 + 点/时/冒号 + 半/分」，下午晚上自动加 12 小时；没有具体时刻时按「一天三次→08:00/12:00/18:00、两次/早晚→08:00/20:00」推断。`parse_dose` 正则提取数字加单位，默认 1 片。这些规则都有 `tests/test_services.py` 单测。

**Q13. SSE 为什么不用 WebSocket？后端流式是怎么写的？（主答：A）**  
对话是「客户端一次请求、服务端多次推送」的单向流，SSE 用普通 HTTP 即可，和 FastAPI `StreamingResponse`、浏览器 `fetch` 的 `ReadableStream` 天然契合；WebSocket 只用于服务端主动提醒，两者职责分离。`/api/chat/stream` 的事件生成器里每个事件写成 `data: {json}\n\n`，并设置 `Cache-Control: no-cache`、`X-Accel-Buffering: no`；因为依赖的 Session 在响应结束后可能关闭，生成器内部另开独立 `Session(engine)` 保证流式过程会话有效。

**Q14. 依从率怎么算的？边界情况怎么处理？（主答：A）**  
`adherence(days)`：遍历最近 N 天，每天的应服次数 = 当日生效计划的时间点数量之和；实服次数 = 当日 `medication_logs` 中 `taken` 数，且不超过应服次数；依从率 = 总实服 / 总应服 ×100 保留 1 位小数；应服为 0 时返回 0。未来日期不计入（只统计到今天），`days` 在接口限制 1–30。

**Q15. 前端流式渲染怎么区分气泡里的文字和工具状态条？（主答：B）**  
`app.js::sendMessage` 解析 SSE：`token` 事件累积写入气泡正文（首个 token 到达时清空「正在思考…」）；`tool_start` 在气泡上方插入状态条并记入 `chips[name]`；`tool_result` 按工具名找到状态条改为「✅ 已调用工具」并把结果放入 title；`done` 用最终 `reply` 校准文本并播放 `audio_url` 或调用 `speak()`。`escapeHtml` 对所有动态内容转义避免 XSS。

---

## 三、规格与实现一致性

**Q16. 规格里的 AC-04.4「已打卡时段不重复推送」在代码哪里体现？（主答：B）**  
在 `app/services/scheduler.py::scan_reminders`：当 `(plan_id, 日期, 时间)` 没有提醒记录时，查询当日该计划的 `taken` 打卡数量，若已服数量大于当前时段的序号，说明这个时段已经打过卡，就创建状态为 `taken` 的提醒记录并 `continue`，不推送。这条规格是 v1.2 新增的，对应 tasks.md §2 第 3 行的联调缺陷记录。

**Q17. 规格里有 14 条功能需求，怎么证明每条都实现了？（主答：A）**  
规格 §6 需求追踪矩阵和设计 §13 一致性追踪把每条 FR 映射到实现文件和验证用例；测试名称可以直接对应，例如 FR-03→`test_vision_recognize_and_identification_chat`，FR-06→`test_websocket_reminder_push`，FR-14→MCP 验证。`python -m pytest -q` 21 个用例覆盖了除纯前端交互与 MCP 外的全部条目，前端与 TTS 由冒烟脚本 12 步和现场演示验证。

**Q18. 开发过程中规格有没有改动？怎么保证代码和文档同步？（主答：A）**  
有，全部记录在 `docs/spec/spec.md` §7 变更记录和 `docs/tasks/tasks.md` §2：v1.1 把离线演示模式上升为正式规格；v1.2 在联调发现重复提醒后新增 AC-04.4/05.4 并修复调度器；v1.3 新增 FR-14 MCP。每次变更同时更新规格、设计、任务三份文档并对应到具体提交。

---

## 四、过程追溯与团队

**Q19. 现场打开 Git 仓库，能说说任意一次提交的背景和对应任务吗？（主答：A/B）**  
可以。`docs/git-history.md` 按时间列出每次提交的短 hash、分支、提交信息、对应任务编号和变更文件；`docs/tasks/tasks.md` 的 T-01～T-19 写明每个任务的目标、产出和提交信息。例如 `feat(agent): 实现 Function Calling 推理循环与离线演示模式 (T-09)` 对应 `agent.py / mock_brain.py / api/chat.py / api/knowledge.py`，需求来源是 FR-03/04/05；`fix(scheduler): 已打卡时段不再重复提醒 (T-13)` 来自联调缺陷，同步更新了规格 AC-04.4。`docs/pr/PR-001~005.md` 保留了每个分支合并前的评审意见。

**Q20. 两个人怎么分工的？工作量如何平衡？遇到分歧怎么解决？（主答：两人）**  
按课程建议双线并行：A 负责后端与智能体（配置、模型、鉴权、CRUD、大模型对接、Function Calling、RAG、MCP），B 负责前端与语音/视觉（视觉识别、TTS/ASR、定时提醒与 WebSocket、老人端和家属端页面、PPT）。文档和测试共同承担，工作量各约 50%。接口先由 A 冻结设计文档 §5 的契约，B 按契约并行开发；每次合并前交叉评审；分歧（例如是否引入独立向量库）以「演示稳定性 + 评分要求 + 实现成本」为标准讨论后决定，并记录在文档的设计决策表里。

---

## 五、开放题速答

| 问题 | 回答要点 |
|---|---|
| 项目的最大创新点？ | 语音+视觉适老化交互闭环；离线演示模式保证任何环境可演示；工具调用可视化；MCP 双接入；漏服协同告警 |
| 最大的难点？ | 让 Function Calling、视觉识别、定时提醒、语音朗读和数据库真正串成业务闭环，而不是五个孤立接口；以及多步工具调用在无 Key 时的稳定复现 |
| 如果给你更多时间？ | ①视频帧分析核对服药动作；②接入社区养老平台多老人管理；③向量库与云端 Embedding 升级；④家属端增加周报推送与定时任务；⑤移动端 PWA 适配 |
| 如何防止大模型给出错误用药建议？ | 系统提示强制先调工具核对再回答；知识库由文档驱动、可审核；回答附「以说明书和医生、药师意见为准」；不提供诊断与处方，仅做提醒和科普 |
| 如何保护老人隐私？ | 密码哈希、JWT、越权 404、家属查看需绑定、密钥不入库不入仓、上传文件随机命名；数据最小化采集 |