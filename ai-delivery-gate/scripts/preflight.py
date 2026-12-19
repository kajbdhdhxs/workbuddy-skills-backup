#!/usr/bin/env python3
"""preflight.py — AI 改动交付前的机器自检。

不做 code review，只做「能不能放心让人看这份 diff」的前置扫描：
改动分类 / 风险规则命中 / 建议验证命令 / 红线项。

用法:
    python preflight.py                      # 对比 HEAD（含未提交改动）
    python preflight.py --base origin/main   # 对比分支基线
    python preflight.py --repo D:/proj --base HEAD~3

退出码: 命中 BLOCK 级规则返回 1，否则 0。
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


# ---------------------------------------------------------------- git helpers

def git(repo: str, *args: str) -> str:
    p = subprocess.run(["git", *args], cwd=repo, capture_output=True)
    return p.stdout.decode("utf-8", errors="replace")


def resolve_base(repo: str, base: str | None) -> str:
    if base:
        return base
    for cand in ("origin/main", "origin/master", "main", "master"):
        if git(repo, "rev-parse", "--verify", "--quiet", cand).strip():
            return cand
    if git(repo, "rev-parse", "--verify", "--quiet", "HEAD~1").strip():
        return "HEAD~1"
    return "HEAD"


def changed_files(repo: str, base: str) -> list[dict]:
    """返回 [{path, added, deleted, status, binary}]"""
    out = git(repo, "diff", "--numstat", base, "--")
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) < 3:
            continue
        a, d, path = parts[0], parts[1], parts[2]
        binary = a == "-"
        rows.append({
            "path": path,
            "added": 0 if binary else int(a),
            "deleted": 0 if binary else int(d),
            "binary": binary,
            "status": "M",
        })
    # 未跟踪的新文件
    untracked = git(repo, "ls-files", "--others", "--exclude-standard")
    for path in untracked.splitlines():
        if not path.strip():
            continue
        full = os.path.join(repo, path)
        try:
            n = sum(1 for _ in open(full, "rb"))
        except OSError:
            n = 0
        rows.append({"path": path, "added": n, "deleted": 0,
                     "binary": False, "status": "A"})
    # 删除的文件
    status = git(repo, "diff", "--name-status", base, "--")
    deleted = {l.split("\t")[1] for l in status.splitlines()
               if l.startswith("D\t") and "\t" in l}
    for r in rows:
        if r["path"] in deleted:
            r["status"] = "D"
    return rows


def added_lines(repo: str, base: str, path: str) -> list[tuple[int, str]]:
    """返回新增行 [(行号, 内容)]，跳过 +++ 头。"""
    diff = git(repo, "diff", "-U0", base, "--", path)
    out, lineno = [], 0
    for line in diff.splitlines():
        if line.startswith("@@"):
            m = re.search(r"\+(\d+)", line)
            lineno = int(m.group(1)) - 1 if m else 0
            continue
        if line.startswith("+++") or line.startswith("---"):
            continue
        if line.startswith("+"):
            lineno += 1
            out.append((lineno, line[1:]))
        elif not line.startswith("-"):
            lineno += 1
    return out


# ------------------------------------------------------------------ classify

EXT_KIND = {
    ".py": "源码", ".js": "源码", ".ts": "源码", ".tsx": "源码", ".jsx": "源码",
    ".java": "源码", ".go": "源码", ".rs": "源码", ".c": "源码", ".cpp": "源码",
    ".cs": "源码", ".php": "源码", ".rb": "源码", ".vue": "源码",
    ".sql": "SQL", ".yml": "配置", ".yaml": "配置", ".properties": "配置",
    ".toml": "配置", ".json": "配置", ".xml": "配置", ".env": "配置",
    ".md": "文档", ".txt": "文档", ".html": "前端", ".css": "前端",
}
DEP_FILES = {"pom.xml", "build.gradle", "build.gradle.kts", "package.json",
             "requirements.txt", "pyproject.toml", "go.mod", "go.sum",
             "Cargo.toml", "Gemfile", "composer.json", "pnpm-lock.yaml",
             "package-lock.json", "yarn.lock"}
SENSITIVE_RE = re.compile(
    r"(^|/)(\.env(\..+)?|[^/]+\.(pem|key|p12|pfx|jks)|id_rsa|id_ed25519|"
    r"secrets?(\..+)?|application[-_.]prod\w*\.\w+|\.npmrc|\.pypirc)$",
    re.IGNORECASE,
)
TEST_RE = re.compile(r"(^|/)(tests?|spec|__tests__)/|(_test\.\w+|\.test\.\w+|Test\.java$|_spec\.rb$)")


def kind_of(path: str) -> str:
    name = os.path.basename(path)
    if name in DEP_FILES:
        return "依赖"
    if TEST_RE.search(path):
        return "测试"
    ext = os.path.splitext(name)[1].lower()
    return EXT_KIND.get(ext, "其他")


# -------------------------------------------------------------------- rules
# (severity, 规则名, 正则, 额外过滤函数名)
SECRET_HINT = re.compile(r"(os\.environ|getenv|process\.env|\$\{|ENV\[|@Value|config\.|settings\.|vault|secretRef)", re.I)
SQL_CONCAT = re.compile(
    r"(?i)(f[\"'].{0,60}\b(select|insert|update|delete)\b|"
    r"[\"'][^\"']{0,80}\b(select|insert|update|delete)\b[^\"']{0,80}[\"']\s*\+|"
    r"\$\{[^}]*\}\s*where|where.{0,30}\$\{)"
)
DDL = re.compile(r"(?i)\b(alter\s+table|drop\s+table|drop\s+column|truncate\s+table|create\s+index|update\s+\w+\s+set|delete\s+from)\b")
DEBUG = re.compile(r"(console\.(log|debug)\(|debugger\s*;|System\.out\.print|fmt\.Print(ln|f)?\(|var_dump\(|(?<![.\w])print\(|alert\()")
EMPTY_CATCH = re.compile(r"(catch\s*\([^)]*\)\s*\{\s*\}|except\b[^:]*:\s*pass\b)")
CATCH_HEAD = re.compile(r"(?i)^\s*(except\b[^:]*:|\}\s*catch\s*\([^)]*\)\s*\{)\s*$")
PRIVATE_ADDR = re.compile(r"(?i)https?://(localhost|127\.0\.0\.1|10\.\d+\.\d+\.\d+|192\.168\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)")
HARDCODE_SECRET = re.compile(
    r"(?i)\b(api[_-]?key|apikey|secret(_key)?|access[_-]?key|password|passwd|pwd|token)\b\s*[:=]\s*[\"'][^\"'\s]{8,}[\"']")
PLACEHOLDER = re.compile(r"(?i)(xxx|your[_-]?|example|placeholder|changeme|dummy|<[^>]+>|\*{3,})")
TODO = re.compile(r"\b(TODO|FIXME|HACK|XXX)\b")
IGNORE_BLOCK = re.compile(r"(?i)(#\s*nosec|preflight:\s*ignore)")


WHITELIST_FILE = os.path.join(".ai-review", "ignore.txt")


def load_whitelist(repo: str) -> list[tuple[str, str]]:
    """读 .ai-review/ignore.txt，格式：规则名 | 路径前缀（# 开头为注释）"""
    rules: list[tuple[str, str]] = []
    path = os.path.join(repo, WHITELIST_FILE)
    if not os.path.isfile(path):
        return rules
    with open(path, encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            rule, _, prefix = line.partition("|")
            rules.append((rule.strip(), prefix.strip()))
    return rules


def filter_whitelist(hits: list[dict], whitelist: list[tuple[str, str]]):
    kept, skipped = [], []
    for h in hits:
        hit = any(
            (not rule or rule == h["rule"]) and (not prefix or h["path"].startswith(prefix))
            for rule, prefix in whitelist
        )
        (skipped if hit else kept).append(h)
    return kept, skipped


def scan(repo: str, base: str, files: list[dict]) -> list[dict]:
    hits = []
    for f in files:
        path, st = f["path"], f["status"]
        # 文件级规则
        if SENSITIVE_RE.search(path) and st != "D":
            hits.append({"sev": "BLOCK", "rule": "敏感文件改动", "path": path,
                         "detail": "密钥/生产配置/凭证类文件，禁止由 AI 自行修改"})
        if path.split("/")[-1] in DEP_FILES and st != "D":
            hits.append({"sev": "WARN", "rule": "依赖变更", "path": path,
                         "detail": "新增或升级依赖需要人工确认来源与版本"})
        if TEST_RE.search(path) and st == "D":
            hits.append({"sev": "BLOCK", "rule": "删除测试文件", "path": path,
                         "detail": "为避免测试失败而删测试，属于作弊式修复"})
        if f["binary"] or f["deleted"] and not f["added"]:
            continue
        if kind_of(path) in ("文档", "其他") and not path.endswith(".sql"):
            continue
        # 行级规则
        lines = added_lines(repo, base, path)
        for i, (lineno, text) in enumerate(lines):
            if not text.strip() or IGNORE_BLOCK.search(text):
                continue
            if HARDCODE_SECRET.search(text) and not SECRET_HINT.search(text) \
                    and not PLACEHOLDER.search(text):
                hits.append({"sev": "BLOCK", "rule": "硬编码凭证", "path": path,
                             "line": lineno, "detail": text.strip()[:100]})
            if PRIVATE_ADDR.search(text):
                hits.append({"sev": "WARN", "rule": "硬编码内网/本地地址", "path": path,
                             "line": lineno, "detail": text.strip()[:100]})
            if SQL_CONCAT.search(text):
                hits.append({"sev": "WARN", "rule": "SQL 字符串拼接", "path": path,
                             "line": lineno, "detail": "疑似拼接 SQL，确认是否参数化"})
            if DDL.search(text):
                hits.append({"sev": "BLOCK", "rule": "数据/表结构变更", "path": path,
                             "line": lineno, "detail": text.strip()[:100]})
            empty_catch = bool(EMPTY_CATCH.search(text)) or (
                bool(CATCH_HEAD.search(text))
                and i + 1 < len(lines)
                and re.fullmatch(r"\s*pass\s*", lines[i + 1][1] or "") is not None
            )
            if empty_catch:
                hits.append({"sev": "BLOCK", "rule": "空异常捕获", "path": path,
                             "line": lineno, "detail": "异常被吞掉，失败会伪装成成功"})
            if DEBUG.search(text) and not TEST_RE.search(path):
                hits.append({"sev": "INFO", "rule": "调试语句残留", "path": path,
                             "line": lineno, "detail": text.strip()[:100]})
            if TODO.search(text):
                hits.append({"sev": "INFO", "rule": "TODO/FIXME", "path": path,
                             "line": lineno, "detail": text.strip()[:100]})
    return hits


# -------------------------------------------------------------- test commands

def suggest_commands(repo: str) -> list[str]:
    def exists(name):
        return os.path.exists(os.path.join(repo, name))

    cmds = []
    if exists("pom.xml"):
        cmds.append("mvn -q test")
    if exists("build.gradle") or exists("build.gradle.kts"):
        cmds.append("./gradlew test")
    if exists("package.json"):
        cmds.append("npm test")
    if exists("requirements.txt") or exists("pyproject.toml"):
        cmds.append("pytest -q")
    if exists("go.mod"):
        cmds.append("go test ./...")
    if exists("Cargo.toml"):
        cmds.append("cargo test")
    if exists("Makefile"):
        cmds.append("make test")
    cmds.append("git diff --stat  # 交付前再看一眼改动面")
    return cmds


# ------------------------------------------------------------------- report

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=".")
    ap.add_argument("--base", default=None)
    ap.add_argument("--no-whitelist", action="store_true",
                    help="忽略 .ai-review/ignore.txt，输出全部命中")
    args = ap.parse_args()

    repo = os.path.abspath(args.repo)
    if not os.path.isdir(os.path.join(repo, ".git")):
        print(f"[!] {repo} 不是 git 仓库，无法比对改动。改用人工清单。")
        return 2

    base = resolve_base(repo, args.base)
    files = changed_files(repo, base)
    raw_hits = scan(repo, base, files)
    whitelist = [] if args.no_whitelist else load_whitelist(repo)
    hits, skipped = filter_whitelist(raw_hits, whitelist)

    add = sum(f["added"] for f in files)
    dele = sum(f["deleted"] for f in files)

    print(f"# 交付前自检报告\n")
    print(f"- 仓库：{repo}")
    print(f"- 基线：{base}")
    print(f"- 改动：{len(files)} 个文件，+{add} / -{dele}")
    if skipped:
        print(f"- 白名单跳过：{len(skipped)} 条（来自 {WHITELIST_FILE}）")
    print()

    if not files:
        print("没有检测到改动。若改动已提交，请用 --base <commit> 指定基线。")
        return 0

    print("## 改动分类\n")
    print("| 文件 | 状态 | + | - | 类型 |")
    print("|---|---|---|---|---|")
    for f in sorted(files, key=lambda x: -x["added"]):
        print(f"| {f['path']} | {f['status']} | {f['added']} | {f['deleted']} | {kind_of(f['path'])} |")
    print()

    # 规模提示
    if add > 400:
        print(f"> [!] 新增 {add} 行，超出一次评审的合理规模，建议拆成多个小提交。\n")

    order = {"BLOCK": 0, "WARN": 1, "INFO": 2}
    if hits:
        print("## 风险命中\n")
        for sev in ("BLOCK", "WARN", "INFO"):
            group = [h for h in hits if h["sev"] == sev]
            if not group:
                continue
            print(f"### {sev}（{len(group)}）\n")
            for h in group[:40]:
                loc = f"{h['path']}:{h['line']}" if h.get("line") else h["path"]
                print(f"- **{h['rule']}** `{loc}` — {h['detail']}")
            if len(group) > 40:
                print(f"- …另有 {len(group) - 40} 条同类命中")
            print()
    else:
        print("## 风险命中\n\n无。注意：扫描通过 ≠ 代码正确，仍需跑测试与独立评审。\n")

    print("## 建议执行的验证命令\n")
    for c in suggest_commands(repo):
        print(f"- `{c}`")
    print()

    print("## 红线核对（人工确认）\n")
    print("- [ ] 鉴权 / 权限 / 登录态")
    print("- [ ] 金额 / 精度 / 幂等")
    print("- [ ] DDL / 数据迁移 / 批量删除")
    print("- [ ] 并发 / 锁 / 事务边界")
    print("- [ ] 对外契约 / 消息 schema")
    print("- [ ] 回滚方式是否明确\n")

    blockers = [h for h in hits if h["sev"] == "BLOCK"]
    if blockers:
        print(f"**结论：不可交付。{len(blockers)} 项 BLOCK 需先处理或人工确认。**")
        return 1
    print("**结论：未发现阻断项。下一步必须跑测试并让独立上下文评审。**")
    return 0


if __name__ == "__main__":
    sys.exit(main())
