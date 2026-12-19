#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step3_render.py — auto-tutorial-generator 的 Step3 驱动：
解析教程 Markdown 里的 <!--DIAGRAM:...--> 块 → 渲染成 SVG → 替换回文档。

用法:
  python step3_render.py 教程.md [--style flat] [--out 输出.md] [--imgdir images]

依赖: 同目录下的 diagram_render.py
"""
import sys
import os
import re
import json
import argparse
import subprocess
import html

HERE = os.path.dirname(os.path.abspath(__file__))
RENDERER = os.path.join(HERE, "diagram_render.py")

BLOCK_RE = re.compile(
    r"<!--DIAGRAM:([\w-]+):([\w-]+)-->(.*?)<!--/DIAGRAM-->", re.S)


def parse_block(body):
    def field(name):
        m = re.search(r"^%s:\s*(.*)$" % name, body, re.M)
        return m.group(1).strip() if m else ""

    title = field("title")
    dtype = field("type")
    layout = field("layout")
    caption = field("caption")

    nodes = []
    for m in re.finditer(r"-\s*id:\s*(\S+?)\s*,\s*label:\s*\"([^\"]*)\"(?:,\s*shape:\s*(\w+))?(?:,\s*group:\s*(\d+))?(?:,\s*layer:\s*(\d+))?", body):
        nodes.append({
            "id": m.group(1),
            "label": m.group(2),
            "shape": m.group(3) or "box",
            "group": int(m.group(4)) if m.group(4) else 0,
            "layer": int(m.group(5)) if m.group(5) else 0,
        })
    edges = []
    # edges 正则：from/to 用非贪婪 (\S+?)，避免贪婪把分隔逗号吞进值里（否则 to="X," 导致 pos 查不到、连线与标签全丢）
    for m in re.finditer(r"-\s*from:\s*(\S+?)\s*,\s*to:\s*(\S+?)(?:\s*,\s*label:\s*\"([^\"]*)\")?", body):
        edges.append({"from": m.group(1), "to": m.group(2), "label": m.group(3) or ""})

    # 仅保留确实在 nodes 里出现的 group/layer（header 节点也有 group）
    spec = {"title": title, "type": dtype, "layout": layout,
            "nodes": nodes, "edges": edges, "caption": caption}
    return spec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("--style", default="flat")
    ap.add_argument("--out")
    ap.add_argument("--imgdir", default="images")
    ap.add_argument("--python", default=sys.executable)
    args = ap.parse_args()

    md_path = args.md
    out_path = args.out or md_path
    base = os.path.dirname(os.path.abspath(md_path))
    imgdir = os.path.join(base, args.imgdir)
    os.makedirs(imgdir, exist_ok=True)

    text = open(md_path, encoding="utf-8").read()
    ok = 0
    fail = 0
    fails = []

    def repl(m):
        nonlocal ok, fail
        did = m.group(1)
        dtype = m.group(2)
        body = m.group(3)
        spec = parse_block(body)
        spec_json = os.path.join(imgdir, "_spec_%s.json" % did)
        svg_path = os.path.join(imgdir, "%s.svg" % did)
        try:
            with open(spec_json, "w", encoding="utf-8") as f:
                json.dump(spec, f, ensure_ascii=False, indent=2)
            r = subprocess.run(
                [args.python, RENDERER, spec_json, svg_path, "--style", args.style],
                capture_output=True, text=True, timeout=60)
            if r.returncode != 0 or not os.path.exists(svg_path):
                raise RuntimeError(r.stderr or "no output")
            # 清理临时 spec 文件为 best-effort：某些沙箱环境禁用删除，
            # 失败也不应影响已成功渲染的 SVG 结果。
            try:
                os.remove(spec_json)
            except Exception:
                pass
            ok += 1
            title = spec.get("title", did)
            caption = spec.get("caption", "")
            rel = "%s/%s.svg" % (args.imgdir, did)
            return "![%s](%s)\n\n*%s*\n" % (title, rel, caption)
        except Exception as e:
            fail += 1
            fails.append((did, str(e)))
            return m.group(0)  # 兜底：保留原结构化块

    new_text = BLOCK_RE.sub(repl, text)

    if out_path != md_path:
        open(out_path, "w", encoding="utf-8").write(new_text)
    else:
        open(out_path, "w", encoding="utf-8").write(new_text)

    print("配图渲染报告: 成功 %d / 失败 %d" % (ok, fail))
    if fails:
        print("失败清单:")
        for did, err in fails:
            print("  - %s: %s" % (did, err))


if __name__ == "__main__":
    main()
