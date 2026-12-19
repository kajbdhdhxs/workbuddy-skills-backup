#!/usr/bin/env python3
"""Vue 3 样式安全护栏：扫描改动文件里的危险 CSS 模式。

用法:
    python style_guard.py <文件或目录> [<文件或目录> ...] [--strict]

检查项（ERROR 必须修，WARN 需给出理由，INFO 提醒确认）:
  ERROR  !important / id 选择器 / 无父锚点的 :deep()
  WARN   style 块无 scoped / 裸标签选择器 / UI 库类名裸选 / 选择器层级过深 /
         无锚点 :global / 通配选择器 / z-index 魔数
  INFO   height:100% 高度链 / position:fixed / overflow:hidden 裁剪风险

退出码：存在 ERROR 时返回 1（--strict 下 WARN 也返回 1）。
"""
import argparse
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

SCAN_EXT = {".vue", ".css", ".scss", ".sass", ".less", ".styl"}
SKIP_DIRS = {"node_modules", ".git", "dist", "build", ".output", ".next",
             "coverage", ".cache", "public", ".vscode"}
UI_PREFIX = re.compile(r"^\.(el|ant|van|var|nut|arco|ivu|t|n|q|p)-", re.I)
BARE_TAG = re.compile(r"^[a-zA-Z][\w-]*$")
ID_SEL = re.compile(r"#[\w-]+")


def relpath(p):
    """跨盘符安全的相对路径（Windows 上 relpath 会因盘符不同抛 ValueError）。"""
    try:
        return os.path.relpath(p).replace("\\", "/")
    except ValueError:
        return os.path.abspath(p).replace("\\", "/")


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return ""


def strip_comments(s):
    """去掉块注释并保留行数，避免注释里的示例触发误报。"""
    out = []
    i, n = 0, len(s)
    while i < n:
        if s.startswith("/*", i):
            j = s.find("*/", i + 2)
            j = n if j == -1 else j + 2
            out.append(re.sub(r"[^\n]", " ", s[i:j]))
            i = j
        else:
            out.append(s[i])
            i += 1
    res = "".join(out)
    lines = []
    for ln in res.split("\n"):
        t = ln.strip()
        lines.append("" if t.startswith(("//", "*", "/*")) else ln)
    return "\n".join(lines)


def iter_rules(css, base=0):
    """产出 (selector, body, abs_offset)，自动下钻 @media/@supports 等 at-rule。"""
    i, n = 0, len(css)
    sel_start = 0
    while i < n:
        if css[i] == "{":
            raw = css[sel_start:i]
            sel = raw.strip()
            lead = len(raw) - len(raw.lstrip())  # 跳过前置空白/换行，保证行号指向选择器本身
            d, j = 1, i + 1
            while j < n and d > 0:
                if css[j] == "{":
                    d += 1
                elif css[j] == "}":
                    d -= 1
                j += 1
            body = css[i + 1:j - 1]
            if sel.startswith("@"):
                yield from iter_rules(body, base + i + 1)
            else:
                yield sel, body, base + sel_start + lead
            i = j
            sel_start = i
        else:
            i += 1


def selector_depth(part):
    toks = [t for t in re.split(r"\s+|>|\+|~", part.strip()) if t and t not in (">", "+", "~")]
    return len(toks)


def check_selector(part, scoped, res):
    p = part.strip()
    if not p:
        return
    if ID_SEL.search(p):
        res.append(("ERROR", f"id 选择器 `{p}` —— 权重过高，后续无法覆盖，改用类锚点"))
    if p.startswith(":deep("):
        res.append(("ERROR", f"无父锚点的 `:deep()` `{p}` —— 会打穿到全局，写成 `.父锚点 :deep(...)`"))
    elif ":deep(" in p and UI_PREFIX.match(p):
        res.append(("WARN", f"`{p}` 父锚点本身是 UI 库类名 —— 换自己的语义锚点"))
    if ":global(" in p and not p.startswith("."):
        res.append(("WARN", f"`{p}` 使用 `:global` 且无根锚点 —— 限定在唯一根类下并写注释说明理由"))
    if BARE_TAG.match(p) and not p.startswith("@"):
        res.append(("WARN", f"裸标签选择器 `{p}` —— 会命中同标签所有节点，加语义类名"))
    if UI_PREFIX.match(p):
        res.append(("WARN", f"直接选中组件库类名 `{p}` —— 影响面不可控，加父锚点或用官方 token/props"))
    if p == "*" or p.startswith("* ") or p.endswith(" *"):
        res.append(("WARN", f"通配选择器 `{p}` —— 组件内禁止写全局重置"))
    d = selector_depth(p)
    if d > 3:
        res.append(("WARN", f"选择器层级 {d} 过深 `{p[:50]}` —— 拆成更浅的锚点，别靠链长提权"))


def check_body(body, res):
    for decl in body.split(";"):
        d = decl.strip()
        if not d:
            continue
        if "!important" in d:
            res.append(("ERROR", f"`{d[:45]}` 含 !important —— 会引发优先级军备竞赛，改用加一层锚点提权"))
            break
    if re.search(r"z-index\s*:\s*\d", body) and "var(" not in body:
        m = re.search(r"z-index\s*:\s*(\d+)", body)
        res.append(("WARN", f"z-index 魔数 `{m.group(1) if m else '?'}` —— 改用项目层级 token 变量"))
    if re.search(r"height\s*:\s*(100%|100vh)", body):
        res.append(("INFO", "height:100% / 100vh —— 确认父链每层都有确定高度，否则改 flex:1"))
    if re.search(r"position\s*:\s*fixed", body):
        res.append(("INFO", "position:fixed —— 祖先若有 transform/filter 会失效，弹层建议 teleport 到 body"))
    if re.search(r"overflow\s*:\s*hidden", body):
        res.append(("INFO", "overflow:hidden —— 确认不会裁剪下拉/阴影/弹层"))


def scan_file(path, rel):
    text = read_text(path)
    if not text:
        return None
    is_vue = path.lower().endswith(".vue")
    findings = []

    if is_vue:
        blocks = list(re.finditer(r"<style([^>]*)>(.*?)</style>", text, re.S | re.I))
        if not blocks:
            if "<template" in text:
                return {"file": rel, "items": [("INFO", "该组件没有 <style> 块，样式可能来自外部文件，需确认来源")]}
            return None
        for m in blocks:
            attrs, body, off = m.group(1), m.group(2), m.start(2)
            scoped = "scoped" in attrs.lower()
            if not scoped:
                findings.append(("WARN", f"<style{attrs.strip()}> 未加 scoped —— 样式会泄漏到全局"))
            scan_block(text, body, off, scoped, findings)
    else:
        scan_block(text, text, 0, False, findings)

    if not findings:
        return None
    return {"file": rel, "items": findings}


def scan_block(text, css, offset, scoped, findings):
    clean = strip_comments(css)
    for sel, body, abs_off in iter_rules(clean, offset):
        line = text.count("\n", 0, abs_off) + 1
        res = []
        for part in sel.split(","):
            check_selector(part, scoped, res)
        check_body(body, res)
        seen = set()
        for lvl, msg in res:
            key = (lvl, msg[:40])
            if key in seen:
                continue
            seen.add(key)
            findings.append((lvl, f"L{line}: {msg}"))


def collect(targets):
    files = []
    for t in targets:
        if os.path.isfile(t):
            files.append(t)
        elif os.path.isdir(t):
            for dp, dn, fn in os.walk(t):
                dn[:] = [d for d in dn if d not in SKIP_DIRS]
                for f in fn:
                    if os.path.splitext(f)[1].lower() in SCAN_EXT:
                        files.append(os.path.join(dp, f))
    return sorted(set(files))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--strict", action="store_true", help="WARN 也算失败")
    args = ap.parse_args()

    files = collect(args.targets)
    if not files:
        print("未找到可扫描的 .vue / .css / .scss / .less 文件")
        return 0

    reports = [r for r in (scan_file(f, relpath(f)) for f in files) if r]

    if not reports:
        print(f"✅ 样式安全检查通过：扫描 {len(files)} 个文件，未发现危险模式")
        return 0

    order = {"ERROR": 0, "WARN": 1, "INFO": 2}
    counts = {"ERROR": 0, "WARN": 0, "INFO": 0}
    print("# 样式安全检查报告")
    print("")
    for r in reports:
        print(f"## `{r['file']}`")
        print("")
        for lvl, msg in sorted(r["items"], key=lambda x: order[x[0]]):
            counts[lvl] += 1
            icon = {"ERROR": "❌", "WARN": "⚠️", "INFO": "ℹ️"}[lvl]
            print(f"- {icon} **{lvl}** {msg}")
        print("")

    print("---")
    print(f"扫描 {len(files)} 个文件 | ERROR {counts['ERROR']} · WARN {counts['WARN']} · INFO {counts['INFO']}")
    if counts["ERROR"]:
        print("结论：存在必须修复的问题，修完再进入构建验证。")
        return 1
    if args.strict and counts["WARN"]:
        print("结论：--strict 模式下 WARN 视为失败。")
        return 1
    print("结论：无阻断性问题。WARN 项需确认影响面，INFO 项逐条核对。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
