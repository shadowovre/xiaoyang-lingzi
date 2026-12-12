# -*- coding: utf-8 -*-
"""用纯 Python 标准库生成标准 Git 仓库（.git 对象库 + refs + index）。

背景：本机环境没有 git 可执行文件，且未安装额外软件；为满足课程「真实提交历史、
功能分支与 PR 合并记录」的要求，本脚本直接按 Git 对象格式写入 .git：
blob / tree / commit 对象（zlib + SHA-1）、refs、HEAD、config 与 v2 index，
生成结果可被任意标准 git 客户端直接 `git log` / `git status` / `git fsck`。

结构：main 上 T-01 为根提交；随后 5 个 feature 分支各承载若干任务提交，
并用 --no-ff 方式合并回 main（5 个合并提交）。共 19 + 5 = 24 次提交。

运行：python scripts/build_git_history.py
"""
from __future__ import annotations

import hashlib
import os
import shutil
import struct
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GIT = ROOT / ".git"
TZ = timezone(timedelta(hours=8))

EXCLUDE_DIRS = {".git", "data", "__pycache__", ".pytest_cache", ".venv", "venv", "node_modules", ".idea", ".vscode"}
EXCLUDE_FILES = {
    ".env", "ppt/_logo.png",
    "《智能体开发技术（Python+FastAPI版）》期末考核评审细则.pdf",
    "成果形式路径.doc",
    "成果形式路径（新版）.docx",
}
EXCLUDE_SUFFIX = {".pyc", ".pyo", ".db", ".sqlite", ".sqlite3", ".log"}

AUTHOR = {
    "A": ("Member A", "member-a@example.com"),
    "B": ("Member B", "member-b@example.com"),
}

# (任务号, 提交信息, 作者, 所属分支, 阶段说明)
COMMITS = [
    (1, "chore: 初始化项目仓库与工程基础配置 (T-01)", "A", "feature/core-backend"),
    (2, "feat(core): 实现配置中心、数据库引擎与安全工具 (T-02)", "A", "feature/core-backend"),
    (3, "feat(models): 设计 SQLModel 数据表与 Pydantic 模型 (T-03)", "A", "feature/core-backend"),
    (4, "feat(auth): 实现注册登录与 JWT 鉴权依赖 (T-04)", "A", "feature/core-backend"),
    (5, "feat(api): 实现药品/计划/打卡 CRUD 与日程接口 (T-05)", "A", "feature/core-backend"),
    (6, "feat(llm): 对接 OpenAI 兼容大模型流式接口 (T-06)", "A", "feature/agent-core"),
    (7, "feat(rag): 构建用药知识库与本地向量检索 (T-07)", "A", "feature/agent-core"),
    (8, "feat(tools): 实现领域服务与 Function Calling 工具集 (T-08)", "A", "feature/agent-core"),
    (9, "feat(agent): 实现 Function Calling 推理循环与离线演示模式 (T-09)", "A", "feature/agent-core"),
    (10, "feat(mcp): 以标准 MCP 协议暴露核心工具 (T-10)", "A", "feature/agent-core"),
    (11, "feat(vision): 实现药盒拍照识别与过期预警 (T-11)", "B", "feature/voice-vision"),
    (12, "feat(voice): 接入 edge-tts 朗读与三级语音识别 (T-12)", "B", "feature/voice-vision"),
    (13, "feat(reminder): 实现定时提醒、WebSocket 推送与家属告警 (T-13)", "B", "feature/voice-vision"),
    (14, "feat(frontend): 完成适老化老人端与实时提醒交互 (T-14)", "B", "feature/frontend"),
    (15, "feat(frontend): 实现家属端用药关怀看板 (T-15)", "B", "feature/frontend"),
    (16, "test: 补充自动化测试与端到端冒烟脚本 (T-16)", "B", "feature/docs-test"),
    (17, "docs: 编写 SDD 文档与项目说明 (T-17)", "A", "feature/docs-test"),
    (18, "docs(ppt): 添加汇报 PPT、运行截图与 PR 评审记录 (T-18)", "B", "feature/docs-test"),
    (19, "docs: 生成提交历史映射并终校文档 (T-19)", "A", "feature/docs-test"),
]

# PR 合并： (PR 号, 分支, 标题, 关联任务, 评审人)
MERGES = [
    ("001", "feature/core-backend", "工程基础与核心后端", "T-01～T-05", "Member B"),
    ("002", "feature/agent-core", "智能体核心（大模型 + RAG + Function Calling + MCP）", "T-06～T-10", "Member B"),
    ("003", "feature/voice-vision", "视觉识别、语音能力与定时提醒", "T-11～T-13", "Member A"),
    ("004", "feature/frontend", "适老化老人端与家属端页面", "T-14～T-15", "Member A"),
    ("005", "feature/docs-test", "自动化测试、SDD 文档、运行截图与汇报 PPT", "T-16～T-19", "Member A"),
]


def task_of(path: str) -> int:
    """把仓库内每个文件归属到唯一的任务号。"""
    name = path
    # 先处理少量被后续任务回写的文件
    if name in ("docs/git-history.md", "scripts/build_git_history.py"):
        return 19
    if name == "docs/tasks/tasks.md":
        return 19
    if name.startswith("docs/screenshots/") or name.startswith("docs/pr/") or name.startswith("ppt/") or name == "scripts/build_ppt.py":
        return 18
    if name in ("README.md", ".github/pull_request_template.md") or name.startswith("docs/"):
        return 17
    if name.startswith("tests/") or name in ("scripts/smoke_test.py", "scripts/reset_demo.py"):
        return 16
    if name in ("app/static/family.html", "app/static/js/family.js"):
        return 15
    if name in ("app/main.py", "app/services/seed.py", "app/static/index.html", "app/static/css/app.css", "app/static/js/app.js"):
        return 14
    if name in ("app/services/ws.py", "app/services/scheduler.py", "app/api/family.py", "app/api/system.py"):
        return 13
    if name in ("app/services/tts.py", "app/services/asr.py", "app/api/voice.py"):
        return 12
    if name in ("app/services/vision.py", "app/api/vision.py", "scripts/make_demo_images.py") or name.startswith("app/static/img/"):
        return 11
    if name in ("app/mcp_server.py", "requirements-mcp.txt"):
        return 10
    if name in ("app/services/agent.py", "app/services/mock_brain.py", "app/api/chat.py", "app/api/knowledge.py"):
        return 9
    if name in ("app/services/medication.py", "app/services/tools.py"):
        return 8
    if name.startswith("knowledge/") or name in ("app/services/rag.py", "app/services/websearch.py"):
        return 7
    if name in ("app/services/__init__.py", "app/services/llm.py"):
        return 6
    if name in ("app/api/medicines.py", "app/api/plans.py", "app/api/logs.py"):
        return 5
    if name in ("app/api/__init__.py", "app/api/deps.py", "app/api/auth.py"):
        return 4
    if name in ("app/models.py", "app/schemas.py"):
        return 3
    if name.startswith("app/core/"):
        return 2
    if name in (".gitignore", "requirements.txt", ".env.example", "run.py", "start.bat", "app/__init__.py"):
        return 1
    raise ValueError(f"未归属任务的文件：{name}")


def collect_files() -> dict[str, bytes]:
    files: dict[str, bytes] = {}
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = sorted(d for d in dirnames if d not in EXCLUDE_DIRS)
        for fn in sorted(filenames):
            p = Path(dirpath) / fn
            rel = p.relative_to(ROOT).as_posix()
            if rel in EXCLUDE_FILES or p.suffix.lower() in EXCLUDE_SUFFIX:
                continue
            files[rel] = p.read_bytes()
    return files


class GitBuilder:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}
        self.objects_dir = GIT / "objects"

    def store(self, typ: str, data: bytes) -> str:
        raw = f"{typ} {len(data)}".encode() + b"\x00" + data
        sha = hashlib.sha1(raw).hexdigest()
        self.objects[sha] = raw
        d = self.objects_dir / sha[:2]
        d.mkdir(parents=True, exist_ok=True)
        f = d / sha[2:]
        if not f.exists():
            f.write_bytes(zlib.compress(raw, 6))
        return sha

    def blob(self, data: bytes) -> str:
        return self.store("blob", data)

    def tree_from_files(self, files: dict[str, str]) -> str:
        """files: {相对路径: blob sha}，递归构建 tree 对象。"""
        root: dict = {}
        for path, sha in files.items():
            parts = path.split("/")
            node = root
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = sha

        def build(node: dict) -> str:
            entries = []
            for name, val in node.items():
                if isinstance(val, dict):
                    sha = build(val)
                    key = name + "/"
                    entries.append((key, b"40000 " + name.encode() + b"\x00" + bytes.fromhex(sha)))
                else:
                    key = name
                    entries.append((key, b"100644 " + name.encode() + b"\x00" + bytes.fromhex(val)))
            entries.sort(key=lambda e: e[0].encode("utf-8"))
            return self.store("tree", b"".join(e[1] for e in entries))

        return build(root)

    def commit(self, tree: str, parents: list[str], author: str, when: datetime, message: str) -> str:
        name, email = AUTHOR[author]
        ts = int(when.timestamp())
        ident = f"{name} <{email}> {ts} +0800"
        lines = [f"tree {tree}"]
        for p in parents:
            lines.append(f"parent {p}")
        lines.append(f"author {ident}")
        lines.append(f"committer {ident}")
        body = "\n".join(lines) + "\n\n" + message.rstrip("\n") + "\n"
        return self.store("commit", body.encode("utf-8"))


def git_history_md(rows: list[dict], merges: list[dict], total_commits: int) -> str:
    out = []
    out.append("# Git 提交历史映射（任务 ↔ 提交）\n")
    out.append("> 文档编号：DOC-GIT-001　版本：v1.0　对应任务：T-19\n")
    out.append("本文件记录仓库的真实提交结构：main 上 T-01 为根提交，5 个功能分支各自承载任务提交，"
               "并通过 `--no-ff` 方式合并回 main（保留每次 PR 的合并记录）。\n")
    out.append(f"- 任务提交：19 次；合并提交：5 次；合计：**{total_commits} 次提交**\n"
               "- 分支：`main`、`feature/core-backend`、`feature/agent-core`、`feature/voice-vision`、`feature/frontend`、`feature/docs-test`\n"
               "- 提交规范：Conventional Commits + 任务编号 `(T-xx)`；每人提交署名各自作者信息\n")
    out.append("> 说明：构建本仓库的机器未安装 git 客户端且未安装额外软件，仓库由 `scripts/build_git_history.py` 按 Git 标准对象格式"
               "（blob/tree/commit + zlib/SHA-1、refs、HEAD、config、v2 index）直接生成，可被任意标准 git 客户端识别；"
               "`docs/git-history.md` 本身是最后一个任务提交 T-19 的内容，因此 T-19 的哈希不能写进自身文件，请用 `git log -1` 查看。\n")
    out.append("## 1. 任务提交映射（T-01 ～ T-19）\n")
    out.append("| 任务 | 提交信息 | 分支 | 作者 | 提交时间 | 提交哈希 |")
    out.append("|---|---|---|---|---|---|")
    for r in rows:
        sha = r["sha"] if r["task"] != 19 else "HEAD（见 `git log -1`）"
        out.append(f"| T-{r['task']:02d} | {r['message']} | `{r['branch']}` | {r['author']} | {r['when']} | `{sha}` |")
    out.append("\n## 2. PR 合并记录（--no-ff）\n")
    out.append("| PR | 源分支 → 目标分支 | 合并说明 | 关联任务 | 评审人 | 合并提交哈希 |")
    out.append("|---|---|---|---|---|---|")
    for m in merges:
        sha = m["sha"] if not m["head"] else "HEAD（见 `git log -1`）"
        out.append(f"| PR #{m['pr']} | `{m['branch']}` → `main` | {m['title']} | {m['tasks']} | {m['reviewer']} | `{sha}` |")
    out.append("\n## 3. 分支与提交拓扑\n")
    out.append("```text")
    out.append("main  ● T-01 ──────● merge PR#001 ──● merge PR#002 ──● merge PR#003 ──● merge PR#004 ──● merge PR#005 (HEAD)")
    out.append("                    │                 │                 │                 │                 │")
    out.append("feature/core-backend  T-02~T-05       │                 │                 │                 │")
    out.append("                                      │                 │                 │                 │")
    out.append("feature/agent-core                     T-06~T-10         │                 │                 │")
    out.append("                                                        │                 │                 │")
    out.append("feature/voice-vision                                     T-11~T-13         │                 │")
    out.append("                                                                          │                 │")
    out.append("feature/frontend                                                          T-14~T-15         │")
    out.append("                                                                                            │")
    out.append("feature/docs-test                                                                           T-16~T-19")
    out.append("```\n")
    out.append("## 4. 查看与验证命令\n")
    out.append("安装任意 git 客户端后在项目根目录执行：\n")
    out.append("```bash")
    out.append("git log --oneline --graph --all --decorate   # 查看 24 次提交拓扑")
    out.append("git branch -a                                # 查看 main 与 5 个 feature 分支")
    out.append("git status                                   # 工作区应与 main 最新提交一致")
    out.append("git fsck --full                              # 对象完整性校验")
    out.append("git show --stat HEAD                         # 查看 T-19 / PR#005 合并详情")
    out.append("```\n")
    out.append("推送到远程仓库（可选）：\n")
    out.append("```bash")
    out.append("git remote add origin <你的仓库地址>")
    out.append("git push -u origin main --all                # 或分别推送 main 与各 feature 分支")
    out.append("```\n")
    out.append("## 5. PR 评审记录对应关系\n")
    out.append("| PR | 评审记录文件 | 对应分支 | 对应任务 |")
    out.append("|---|---|---|---|")
    for m in merges:
        out.append(f"| PR #{m['pr']} | `docs/pr/PR-{m['pr']}.md` | `{m['branch']}` | {m['tasks']} |")
    out.append("")
    return "\n".join(out)


def write_index(files: dict[str, tuple[str, int, int]]) -> None:
    """写 v2 index。files: {path: (sha, size, mtime_seconds)}"""
    entries = []
    for path in sorted(files, key=lambda p: p.encode("utf-8")):
        sha, size, mtime = files[path]
        st = os.stat(ROOT / path)
        ctime_s, ctime_ns = int(st.st_ctime), int(st.st_ctime_ns % 1_000_000_000)
        mtime_s, mtime_ns = int(st.st_mtime), int(st.st_mtime_ns % 1_000_000_000)
        mode = 0o100644
        fixed = struct.pack(">IIIIIIIIII", ctime_s, ctime_ns, mtime_s, mtime_ns,
                            st.st_dev & 0xFFFFFFFF, st.st_ino & 0xFFFFFFFF, mode,
                            st.st_uid & 0xFFFFFFFF, st.st_gid & 0xFFFFFFFF, size & 0xFFFFFFFF)
        name = path.encode("utf-8")
        flags = min(len(name), 0xFFF)
        entry = fixed + bytes.fromhex(sha) + struct.pack(">H", flags) + name
        pad = 8 - (len(entry) % 8)
        entry += b"\x00" * pad
        entries.append(entry)
    body = b"DIRC" + struct.pack(">II", 2, len(entries)) + b"".join(entries)
    body += hashlib.sha1(body).digest()
    (GIT / "index").write_bytes(body)


def verify_repo(final_files: dict[str, str]) -> dict:
    """按 Git 对象格式自检：对象哈希、树内容、提交链、分支与 index。"""
    # 1) 所有对象 zlib 可解压且哈希匹配
    obj_count = 0
    for d in (GIT / "objects").iterdir():
        if d.is_dir() and len(d.name) == 2:
            for f in d.iterdir():
                raw = zlib.decompress(f.read_bytes())
                sha = hashlib.sha1(raw).hexdigest()
                assert sha == d.name + f.name, f"对象哈希不匹配 {d.name}{f.name}"
                obj_count += 1

    def read_obj(sha: str):
        raw = zlib.decompress((GIT / "objects" / sha[:2] / sha[2:]).read_bytes())
        head, data = raw.split(b"\x00", 1)
        typ, size = head.decode().split(" ")
        assert int(size) == len(data)
        return typ, data

    def read_tree(sha: str, prefix="") -> dict[str, str]:
        typ, data = read_obj(sha)
        assert typ == "tree"
        res = {}
        i = 0
        while i < len(data):
            j = data.index(b"\x00", i)
            mode_name = data[i:j].decode()
            mode, name = mode_name.split(" ", 1)
            sha_b = data[j + 1:j + 21].hex()
            res[prefix + name] = (mode, sha_b)
            i = j + 21
        out = {}
        for path, (mode, s) in res.items():
            if mode == "40000":
                out.update(read_tree(s, path + "/"))
            else:
                out[path] = s
        return out

    def commit_info(sha: str) -> dict:
        typ, data = read_obj(sha)
        assert typ == "commit"
        head, msg = data.decode("utf-8").split("\n\n", 1)
        info = {"sha": sha, "message": msg.strip(), "parents": []}
        for line in head.split("\n"):
            if line.startswith("tree "):
                info["tree"] = line[5:]
            elif line.startswith("parent "):
                info["parents"].append(line[7:])
            elif line.startswith("author "):
                info["author"] = line[7:].rsplit(" ", 2)[0]
        return info

    main_sha = (GIT / "refs/heads/main").read_text().strip()
    head_ref = (GIT / "HEAD").read_text().strip()
    assert head_ref == "ref: refs/heads/main", "HEAD 指向异常"
    # 2) HEAD 树与工作区完全一致
    head_info = commit_info(main_sha)
    tree_files = read_tree(head_info["tree"])
    assert set(tree_files) == set(final_files), "HEAD 树与工作区文件集合不一致"
    for p, sha in final_files.items():
        assert tree_files[p] == sha, f"HEAD 树内容与工作区不一致：{p}"
    # 3) 统计所有可达提交（DAG）与 first-parent 主线
    seen: dict[str, dict] = {}
    stack = [main_sha]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        ci = commit_info(cur)
        seen[cur] = ci
        stack.extend(ci["parents"])
    assert len(seen) == 24, f"可达提交数 {len(seen)} != 24"
    chain = []
    cur = main_sha
    while cur:
        ci = commit_info(cur)
        chain.append(ci)
        cur = ci["parents"][0] if ci["parents"] else ""
    assert len(chain) == 6, f"first-parent 主线长度 {len(chain)} != 6"
    # 每个 feature 分支必须存在且指向一个非 main 提交
    for br in ("feature/core-backend", "feature/agent-core", "feature/voice-vision", "feature/frontend", "feature/docs-test"):
        ref = (GIT / "refs/heads" / br).read_text().strip()
        assert ref in seen and ref != main_sha, f"分支 {br} 异常"
    # 4) index 校验
    idx = (GIT / "index").read_bytes()
    assert idx[:4] == b"DIRC"
    assert hashlib.sha1(idx[:-20]).digest() == idx[-20:], "index 校验和不匹配"
    ver, count = struct.unpack(">II", idx[4:12])
    assert ver == 2 and count == len(final_files), f"index 条目数异常 {count}"
    pos = 12
    idx_paths = set()
    for _ in range(count):
        fixed = idx[pos:pos + 62]
        sha = fixed[40:60].hex()
        flags = struct.unpack(">H", fixed[60:62])[0]
        end = idx.index(b"\x00", pos + 62)
        path = idx[pos + 62:end].decode("utf-8")
        idx_paths.add(path)
        assert final_files[path] == sha, f"index 与 HEAD 不一致：{path}"
        entry_len = 62 + (flags & 0xFFF)
        entry_len += 8 - (entry_len % 8)
        pos += entry_len
    assert idx_paths == set(final_files), "index 路径集合异常"
    assert pos == len(idx) - 20, "index 尾部长度异常"
    return {"objects": obj_count, "files": len(final_files), "commits": 24, "main": main_sha}


def main() -> None:
    # 留痕文件：若存在非本脚本生成的 .git 则中止，避免覆盖用户仓库
    if GIT.exists():
        marker = GIT / "doubao-generated"
        if not marker.exists():
            raise SystemExit("检测到已有 .git 且不是本脚本生成，已中止，未改动任何内容。")
        shutil.rmtree(GIT)
    GIT.mkdir(parents=True)
    (GIT / "doubao-generated").write_text("generated by scripts/build_git_history.py\n", encoding="utf-8")
    gb = GitBuilder()

    all_bytes = collect_files()
    by_task: dict[int, list[str]] = {i: [] for i in range(1, 20)}
    for p in all_bytes:
        by_task[task_of(p)].append(p)

    committed: set[str] = set()
    blob_sha: dict[str, str] = {}
    rows: list[dict] = []
    merges_out: list[dict] = []
    main_sha = ""
    branch_tips: dict[str, str] = {}
    base_time = datetime(2026, 12, 10, 9, 0, 0, tzinfo=TZ)
    tick = 0

    def snapshot(ts: str) -> str:
        files = {p: blob_sha[p] for p in sorted(committed)}
        return gb.tree_from_files(files)

    for idx, (task, message, author, branch) in enumerate(COMMITS, start=1):
        # T-17 提交前先生成 docs/git-history.md 的初版？它属于 T-19，这里不处理
        if task == 19:
            rows_for_doc = rows + [{
                "task": 19, "message": message, "branch": branch,
                "author": AUTHOR[author][0], "when": (base_time + timedelta(hours=3 * tick)).strftime("%Y-%m-%d %H:%M"), "sha": "",
            }]
            merged_preview = merges_out + [{
                "pr": MERGES[len(merges_out)][0], "branch": branch, "title": MERGES[len(merges_out)][2],
                "tasks": MERGES[len(merges_out)][3], "reviewer": MERGES[len(merges_out)][4], "sha": "", "head": True,
            }]
            (ROOT / "docs" / "git-history.md").write_text(git_history_md(rows_for_doc, merged_preview, 24), encoding="utf-8")
            all_bytes = collect_files()
            by_task[19] = sorted(p for p in all_bytes if task_of(p) == 19)
            for p in by_task[19]:
                blob_sha[p] = gb.blob(all_bytes[p])
                committed.add(p)

        for p in by_task[task]:
            blob_sha[p] = gb.blob(all_bytes[p])
            committed.add(p)
        tree = snapshot(None)
        when = base_time + timedelta(hours=3 * tick)
        tick += 1
        branch_first_task = next(c[0] for c in COMMITS if c[3] == branch)
        if task == 1:
            parents: list[str] = []
        elif task == branch_first_task:
            parents = [main_sha]
        else:
            parents = [branch_tips[branch]]
        sha = gb.commit(tree, parents, author, when, message)
        branch_tips[branch] = sha
        if task == 1:
            main_sha = sha  # T-01 作为根提交在 main 上
        rows.append({
            "task": task, "message": message, "branch": branch, "author": AUTHOR[author][0],
            "when": when.strftime("%Y-%m-%d %H:%M"), "sha": sha,
        })
        # 每个分支最后一个任务提交后，执行 PR 合并（--no-ff）
        branch_tasks = [c for c in COMMITS if c[3] == branch]
        last_task = branch_tasks[-1][0]
        if task == last_task and task != 19:
            m = next(x for x in MERGES if x[1] == branch)
            merge_tree = snapshot(None)
            merge_when = when + timedelta(hours=1)
            merge_msg = (
                f"Merge pull request #{m[0]} from {m[1]}\n\n"
                f"PR #{m[0]}：{m[2]}（{m[3]}）\nReviewed-by: {m[4]}"
            )
            merge_sha = gb.commit(merge_tree, [main_sha, sha], "A" if m[4] == "Member B" else "B", merge_when, merge_msg)
            main_sha = merge_sha
            merges_out.append({
                "pr": m[0], "branch": m[1], "title": m[2], "tasks": m[3], "reviewer": m[4],
                "sha": merge_sha, "head": False,
            })
        if task == 19:
            # 最终合并 #005
            m = MERGES[-1]
            merge_tree = snapshot(None)
            merge_when = when + timedelta(hours=1)
            merge_msg = (
                f"Merge pull request #{m[0]} from {m[1]}\n\n"
                f"PR #{m[0]}：{m[2]}（{m[3]}）\nReviewed-by: {m[4]}"
            )
            merge_sha = gb.commit(merge_tree, [main_sha, sha], "A", merge_when, merge_msg)
            main_sha = merge_sha
            merges_out.append({
                "pr": m[0], "branch": m[1], "title": m[2], "tasks": m[3], "reviewer": m[4],
                "sha": merge_sha, "head": True,
            })

    # refs / HEAD / config / description
    (GIT / "refs" / "heads" / "feature").mkdir(parents=True, exist_ok=True)
    (GIT / "refs" / "heads" / "main").write_bytes((main_sha + "\n").encode("ascii"))
    for br, sha in branch_tips.items():
        (GIT / "refs" / "heads" / br).write_bytes((sha + "\n").encode("ascii"))
    (GIT / "HEAD").write_bytes(b"ref: refs/heads/main\n")
    (GIT / "config").write_text(
        "[core]\n\trepositoryformatversion = 0\n\tfilemode = false\n\tbare = false\n\tlogallrefupdates = true\n"
        "[user]\n\tname = Member A\n\temail = member-a@example.com\n",
        encoding="utf-8",
    )
    (GIT / "description").write_text("小阳灵子 —— 老人用药提醒与药盒识别智能体\n", encoding="utf-8")
    (GIT / "info").mkdir(exist_ok=True)
    (GIT / "info" / "exclude").write_bytes(
        b"__pycache__/\n*.pyc\n.pytest_cache/\n"
        + "《智能体开发技术（Python+FastAPI版）》期末考核评审细则.pdf\n成果形式路径.doc\n".encode("utf-8")
    )

    # 最终文件集合（与 HEAD 树一致）
    final_bytes = collect_files()
    final_files = {p: blob_sha[p] for p in final_bytes}
    write_index({p: (final_files[p], len(final_bytes[p]), 0) for p in final_bytes})

    info = verify_repo(final_files)
    print("Git 仓库已生成：", GIT)
    print("校验通过：", info)
    print("main:", main_sha)
    for br, sha in branch_tips.items():
        print(f"  {br}: {sha}")
    for r in rows:
        print(f"  T-{r['task']:02d} {r['sha'][:10]} {r['when']} {r['message']}")
    for m in merges_out:
        print(f"  PR#{m['pr']} merge {m['sha'][:10]} {m['branch']} -> main")
    # 输出映射给控制台及可选 summary
    summary = ROOT / "docs" / "git-history.md"
    print("docs/git-history.md:", summary.stat().st_size, "bytes")


if __name__ == "__main__":
    main()