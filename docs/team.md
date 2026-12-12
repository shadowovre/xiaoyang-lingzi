# 团队分工与协作说明

> 文档编号：DOC-TEAM-001　版本：v1.2　团队规模：2 人  
> 分工原则：按课程建议「后端 + 智能体」与「前端 + 语音/视觉」双线并行，文档与测试共同承担。

---

## 1. 成员与分工

| 维度 | 组员 A（后端 + 智能体） | 组员 B（前端 + 语音/视觉） |
|---|---|---|
| 学号 / 姓名 | （提交前填写） | （提交前填写） |
| 核心职责 | FastAPI 架构、数据模型、鉴权、业务 CRUD、大模型对接、Function Calling 智能体、RAG、MCP、后端测试 | 药盒视觉识别、TTS/ASR、定时提醒与 WebSocket、老人端/家属端页面、联调、截图、汇报 PPT |
| 负责文件 | `app/core/**`、`app/models.py`、`app/schemas.py`、`app/api/{deps,auth,medicines,plans,logs,chat,knowledge}.py`、`app/services/{llm,rag,tools,agent,mock_brain,medication,websearch,seed}.py`、`app/mcp_server.py`、`tests/test_services.py` 部分、`knowledge/**` | `app/services/{vision,tts,asr,ws,scheduler}.py`、`app/api/{vision,voice,family,system}.py`、`app/static/**`、`app/main.py`、`scripts/**`、`tests/test_api.py`、`docs/screenshots/**`、`ppt/**` |
| 对应任务 | T-01 ～ T-10 | T-11 ～ T-16、T-18 |
| 文档分工 | `proposal.md` 技术选型、`spec/spec.md` 功能需求、`design/technical-design.md`、`tasks/tasks.md`、`defense-qa.md` 后端/智能体部分 | `proposal.md` 用户画像/竞品/商业模式、`deployment.md`、`team.md`、`demo-script.md`、`defense-qa.md` 前端/语音视觉部分 |
| 工作量 | 约 50%（后端 11 个模块 + 智能体核心 6 个模块 + 文档） | 约 50%（视觉/语音/调度/前端双页面 + 测试脚本 + PPT） |
| 汇报分工 | 0:00–2:20：背景、需求、SDD 流程、技术架构 | 2:20–5:00：智能体核心、视觉与语音、工程化、Git 协作、总结 |
| 现场演示 | 解说演示步骤与预期现象 | 操作电脑完成 2 分钟现场演示 |
| 答辩主答 | 大模型对接、Function Calling、RAG、数据库、鉴权、MCP、规格一致性 | 语音 ASR/TTS、视觉识别、WebSocket/定时任务、前端联调、演示故障处理 |

> 交叉评审：每个人的 PR 由另一人评审并填写 `docs/pr/PR-00X.md`；核心模块（`agent.py`、`scheduler.py`、`app.js`）双方共同走读一遍，保证任何一人都能在答辩中解释对方代码。

---

## 2. 协作流程

```mermaid
flowchart LR
    A["需求/规格讨论<br/>docs/spec"] --> B["拆分任务<br/>docs/tasks T-xx"]
    B --> C["切 feature 分支<br/>feature/xxx"]
    C --> D["小步提交<br/>type(scope): 描述 (T-xx)"]
    D --> E["提 PR<br/>按 PR 模板填写"]
    E --> F["另一人评审<br/>docs/pr/PR-00x.md"]
    F -->|修改意见| D
    F -->|通过| G["--no-ff 合并至 main"]
    G --> H["同步更新 tasks/spec/design"]
```

### 2.1 分支模型

| 分支 | 用途 | 合并方式 |
|---|---|---|
| `main` | 始终可运行、可演示的稳定版本 | 仅接受 PR 合并 |
| `feature/core-backend` | 阶段一：工程基础 + 核心后端（T-01～T-05） | PR-001 → `--no-ff` 合并 |
| `feature/agent-core` | 阶段二：大模型 + RAG + 工具 + 智能体 + MCP（T-06～T-10） | PR-002 |
| `feature/voice-vision` | 阶段三：视觉、语音、提醒、家属端接口（T-11～T-13） | PR-003 |
| `feature/frontend` | 阶段四：应用入口 + 老人端 + 家属端页面（T-14～T-15） | PR-004 |
| `feature/docs-test` | 阶段五：测试、SDD 文档、截图、PPT（T-16～T-19） | PR-005 |

### 2.2 提交规范（Conventional Commits + 任务编号）

`<type>(<scope>): <中文描述> (T-编号)`，type 取 `feat / fix / docs / test / chore / refactor`。  
示例：`feat(agent): 实现 Function Calling 推理循环与离线演示模式 (T-09)`、`fix(scheduler): 已打卡时段不再重复提醒 (T-13)`。

要求：
- 一次提交只做一件事，粒度对应一个任务或一个修复点；
- 不同模块分属不同提交，禁止一次性打包全部代码；
- 提交信息说明「做了什么」，涉及规格变更的在正文注明对应 AC 编号；
- 不提交 `.env`、`data/`、`__pycache__`、密钥与构建产物。

### 2.3 评审清单（每次 PR 必查）

1. 是否符合 `docs/spec/spec.md` 对应验收标准；
2. 是否新增/更新测试且 `pytest` 全绿；
3. 是否有越权访问、密钥泄露、未校验输入等安全问题；
4. 命名、注释、类型标注是否清晰；
5. 是否同步更新 `docs/tasks/tasks.md` 与相关设计/规格文档。

---

## 3. 沟通与过程记录

- 每日站会式同步（15 分钟）：昨天完成、今天计划、阻塞点，对应任务状态更新到 `docs/tasks/tasks.md`；
- 接口先行：A 先冻结 `docs/design/technical-design.md` §5 接口定义与 SSE/WS 事件格式，B 按契约开发前端，联调时未出现接口字段不一致；
- 缺陷同步：联调发现的 6 个问题全部记录在 `docs/tasks/tasks.md` §2，含原因、处理与规格同步条目；
- 所有 PR 评审意见留档于 `docs/pr/PR-001.md` ～ `PR-005.md`，可现场打开对应文件说明。

---

## 4. 贡献度自评

| 成员 | 代码量占比（估） | 文档占比（估） | 汇报/演示 | 综合 |
|---|---|---|---|---|
| 组员 A | 约 50% | 约 50% | 前半场讲解 + 演示解说 | 50% |
| 组员 B | 约 50% | 约 50% | 后半场讲解 + 演示操作 | 50% |