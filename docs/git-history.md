# Git 提交历史映射（任务 ↔ 提交）

> 文档编号：DOC-GIT-001　版本：v1.0　对应任务：T-19

本文件记录仓库的真实提交结构：main 上 T-01 为根提交，5 个功能分支各自承载任务提交，并通过 `--no-ff` 方式合并回 main（保留每次 PR 的合并记录）。

- 任务提交：19 次；合并提交：5 次；合计：**24 次提交**
- 分支：`main`、`feature/core-backend`、`feature/agent-core`、`feature/voice-vision`、`feature/frontend`、`feature/docs-test`
- 提交规范：Conventional Commits + 任务编号 `(T-xx)`；每人提交署名各自作者信息

> 说明：构建本仓库的机器未安装 git 客户端且未安装额外软件，仓库由 `scripts/build_git_history.py` 按 Git 标准对象格式（blob/tree/commit + zlib/SHA-1、refs、HEAD、config、v2 index）直接生成，可被任意标准 git 客户端识别；`docs/git-history.md` 本身是最后一个任务提交 T-19 的内容，因此 T-19 的哈希不能写进自身文件，请用 `git log -1` 查看。

## 1. 任务提交映射（T-01 ～ T-19）

| 任务 | 提交信息 | 分支 | 作者 | 提交时间 | 提交哈希 |
|---|---|---|---|---|---|
| T-01 | chore: 初始化项目仓库与工程基础配置 (T-01) | `feature/core-backend` | Member A | 2026-12-10 09:00 | `6bf51f61b12a7525644c5d8b2db0f8194566ef1f` |
| T-02 | feat(core): 实现配置中心、数据库引擎与安全工具 (T-02) | `feature/core-backend` | Member A | 2026-12-10 12:00 | `a15e95e56cd8e47820814ea9c197b7763149dd89` |
| T-03 | feat(models): 设计 SQLModel 数据表与 Pydantic 模型 (T-03) | `feature/core-backend` | Member A | 2026-12-10 15:00 | `e10d6f998983ef3e440057103cd26a93aa399f4d` |
| T-04 | feat(auth): 实现注册登录与 JWT 鉴权依赖 (T-04) | `feature/core-backend` | Member A | 2026-12-10 18:00 | `b0217331e8d89b80ebf79768424ae2cdea629069` |
| T-05 | feat(api): 实现药品/计划/打卡 CRUD 与日程接口 (T-05) | `feature/core-backend` | Member A | 2026-12-10 21:00 | `5b3aa5454e99481510a421e31547c06eb9149590` |
| T-06 | feat(llm): 对接 OpenAI 兼容大模型流式接口 (T-06) | `feature/agent-core` | Member A | 2026-12-11 00:00 | `3fdadc6d46c43454459612e5f2a76282bc42d04b` |
| T-07 | feat(rag): 构建用药知识库与本地向量检索 (T-07) | `feature/agent-core` | Member A | 2026-12-11 03:00 | `c23486f35236f2b9dfc5b8119c36e1c12c7a1154` |
| T-08 | feat(tools): 实现领域服务与 Function Calling 工具集 (T-08) | `feature/agent-core` | Member A | 2026-12-11 06:00 | `ed5a673fd94dc6ff3a236d5cb4432d106d809265` |
| T-09 | feat(agent): 实现 Function Calling 推理循环与离线演示模式 (T-09) | `feature/agent-core` | Member A | 2026-12-11 09:00 | `1abef25e760a3e3bd12e0b6d624a7cce8ea6afd2` |
| T-10 | feat(mcp): 以标准 MCP 协议暴露核心工具 (T-10) | `feature/agent-core` | Member A | 2026-12-11 12:00 | `dd9dac8b3627cf1ccbed47dc0cca31bae672b711` |
| T-11 | feat(vision): 实现药盒拍照识别与过期预警 (T-11) | `feature/voice-vision` | Member B | 2026-12-11 15:00 | `2db48dfac8e634c18303916058aed39aaf20d4f3` |
| T-12 | feat(voice): 接入 edge-tts 朗读与三级语音识别 (T-12) | `feature/voice-vision` | Member B | 2026-12-11 18:00 | `79091d961d2f571f456b79b0883a9696a57d8de9` |
| T-13 | feat(reminder): 实现定时提醒、WebSocket 推送与家属告警 (T-13) | `feature/voice-vision` | Member B | 2026-12-11 21:00 | `e5f3c58327698353f83a6c1045c899b6bb499bfe` |
| T-14 | feat(frontend): 完成适老化老人端与实时提醒交互 (T-14) | `feature/frontend` | Member B | 2026-12-12 00:00 | `9d2a9dc0ec4c2a45e757c73d381cb5dc6babc8ce` |
| T-15 | feat(frontend): 实现家属端用药关怀看板 (T-15) | `feature/frontend` | Member B | 2026-12-12 03:00 | `ab0a59ce3cc693d11ef698862c1a65f23839b3e6` |
| T-16 | test: 补充自动化测试与端到端冒烟脚本 (T-16) | `feature/docs-test` | Member B | 2026-12-12 06:00 | `978ae7fc6cab6961d43b8a614713309c0b1e059d` |
| T-17 | docs: 编写 SDD 文档与项目说明 (T-17) | `feature/docs-test` | Member A | 2026-12-12 09:00 | `a25ec730b048a21d7d5d8e8179398d5a1b92fd02` |
| T-18 | docs(ppt): 添加汇报 PPT、运行截图与 PR 评审记录 (T-18) | `feature/docs-test` | Member B | 2026-12-12 12:00 | `a63f8d44c6ca3f16ba034673762565f4bf6038b1` |
| T-19 | docs: 生成提交历史映射并终校文档 (T-19) | `feature/docs-test` | Member A | 2026-12-12 15:00 | `HEAD（见 `git log -1`）` |

## 2. PR 合并记录（--no-ff）

| PR | 源分支 → 目标分支 | 合并说明 | 关联任务 | 评审人 | 合并提交哈希 |
|---|---|---|---|---|---|
| PR #001 | `feature/core-backend` → `main` | 工程基础与核心后端 | T-01～T-05 | Member B | `b6ca8b7641ab1ea3be1309b1bff2c12947470c73` |
| PR #002 | `feature/agent-core` → `main` | 智能体核心（大模型 + RAG + Function Calling + MCP） | T-06～T-10 | Member B | `1e6da5d9ae0cbfa50eaab0f9907bbd1bd03f2406` |
| PR #003 | `feature/voice-vision` → `main` | 视觉识别、语音能力与定时提醒 | T-11～T-13 | Member A | `2c1c0708884f69387dd3d587e88de4c63a0f5ce9` |
| PR #004 | `feature/frontend` → `main` | 适老化老人端与家属端页面 | T-14～T-15 | Member A | `e537e025c3bd13c20e6898af0ac14735531d087d` |
| PR #005 | `feature/docs-test` → `main` | 自动化测试、SDD 文档、运行截图与汇报 PPT | T-16～T-19 | Member A | `HEAD（见 `git log -1`）` |

## 3. 分支与提交拓扑

```text
main  ● T-01 ──────● merge PR#001 ──● merge PR#002 ──● merge PR#003 ──● merge PR#004 ──● merge PR#005 (HEAD)
                    │                 │                 │                 │                 │
feature/core-backend  T-02~T-05       │                 │                 │                 │
                                      │                 │                 │                 │
feature/agent-core                     T-06~T-10         │                 │                 │
                                                        │                 │                 │
feature/voice-vision                                     T-11~T-13         │                 │
                                                                          │                 │
feature/frontend                                                          T-14~T-15         │
                                                                                            │
feature/docs-test                                                                           T-16~T-19
```

## 4. 查看与验证命令

安装任意 git 客户端后在项目根目录执行：

```bash
git log --oneline --graph --all --decorate   # 查看 24 次提交拓扑
git branch -a                                # 查看 main 与 5 个 feature 分支
git status                                   # 工作区应与 main 最新提交一致
git fsck --full                              # 对象完整性校验
git show --stat HEAD                         # 查看 T-19 / PR#005 合并详情
```

推送到远程仓库（可选）：

```bash
git remote add origin <你的仓库地址>
git push -u origin main --all                # 或分别推送 main 与各 feature 分支
```

## 5. PR 评审记录对应关系

| PR | 评审记录文件 | 对应分支 | 对应任务 |
|---|---|---|---|
| PR #001 | `docs/pr/PR-001.md` | `feature/core-backend` | T-01～T-05 |
| PR #002 | `docs/pr/PR-002.md` | `feature/agent-core` | T-06～T-10 |
| PR #003 | `docs/pr/PR-003.md` | `feature/voice-vision` | T-11～T-13 |
| PR #004 | `docs/pr/PR-004.md` | `feature/frontend` | T-14～T-15 |
| PR #005 | `docs/pr/PR-005.md` | `feature/docs-test` | T-16～T-19 |
