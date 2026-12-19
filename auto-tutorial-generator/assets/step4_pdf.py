#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
step4_pdf.py — auto-tutorial-generator 的 PDF 渲染步骤
把 Step1~Step3 产出的 Markdown 教程（含 SVG 配图）渲染成一份
手机可读、图片内嵌、带目录的 PDF 文档。

渲染引擎：优先用系统已装的 Microsoft Edge / Google Chrome 无头打印
（对 SVG 还原度最高、分页最稳）。无需联网、无需额外密钥。

用法:
    python step4_pdf.py 教程.md [--out 教程.pdf] [--browser auto|edge|chrome]
依赖:
    pip install markdown   (在隔离 venv 中)
    markdown 扩展: tables, fenced_code, toc
"""
import argparse
import base64
import html
import os
import re
import shutil
import subprocess
import sys

# ---------- 浏览器探测 ----------
def find_browser(prefer="auto"):
    candidates = []
    if prefer == "edge":
        candidates = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
    elif prefer == "chrome":
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
    else:  # auto: 都列上，按顺序取第一个存在
        candidates = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ]
    # PATH 里也找一下
    for name in ("msedge", "chrome", "chromium", "google-chrome"):
        p = shutil.which(name)
        if p and p not in candidates:
            candidates.insert(0, p)
    for c in candidates:
        if c and os.path.isfile(c):
            return c
    return None


# ---------- 提取标题与导语 ----------
def extract_title_subtitle(md_text):
    """从 Markdown 提取首个 # 标题作为封面标题，并取紧随其后的导语(引文/首段)作副标题。
    返回 (title, subtitle, body_md)，其中 body_md 已去掉首行标题，避免与封面重复。"""
    lines = md_text.splitlines()
    title = None
    body_start = 0
    # 找到第一个 # 一级标题
    for i, ln in enumerate(lines):
        s = ln.strip()
        if s.startswith("# "):
            title = s[2:].strip()
            body_start = i + 1
            break
        if s == "":
            continue
        break  # 首行非空且非标题，停止寻找

    # 跳过标题后的空行
    j = body_start
    while j < len(lines) and lines[j].strip() == "":
        j += 1

    subtitle = ""
    # 优先取紧随标题的引用块（导语）
    if j < len(lines) and lines[j].lstrip().startswith(">"):
        quote = []
        while j < len(lines) and lines[j].lstrip().startswith(">"):
            quote.append(lines[j].lstrip()[1:].strip())
            j += 1
        subtitle = " ".join(quote)
    else:
        # 否则取首个普通段落
        for k in range(j, min(j + 6, len(lines))):
            t = lines[k].strip()
            if t and not t.startswith("#") and not t.startswith(">"):
                subtitle = re.sub(r"[*_`#>]", "", t)
                break

    body_md = "\n".join(lines[body_start:])
    return title, subtitle, body_md


# ---------- Markdown -> HTML ----------
def md_to_html(md_text, base_dir, fallback_title=""):
    import markdown
    title, subtitle, body_md = extract_title_subtitle(md_text)
    if not title:
        title = fallback_title or "教程"

    # 仅用 md.toc 生成一份目录（不再往正文注入 [TOC]，避免目录重复）
    md = markdown.Markdown(
        extensions=["tables", "fenced_code", "toc", "sane_lists"],
        extension_configs={"toc": {"title": "目录"}},
    )
    body = md.convert(body_md)
    toc = getattr(md, "toc", "")

    # 内联图片：把 <img src="x"> 替换成内嵌内容，保证 PDF 不丢图
    def inline_imgs(html_text):
        def repl(m):
            tag = m.group(0)
            src_m = re.search(r'src="([^"]+)"', tag)
            alt_m = re.search(r'alt="([^"]*)"', tag)
            if not src_m:
                return tag
            src = src_m.group(1)
            alt = alt_m.group(1) if alt_m else ""
            # 解析绝对路径
            if src.startswith("data:"):
                return tag  # 已是内嵌
            if os.path.isabs(src):
                ap = src
            else:
                ap = os.path.normpath(os.path.join(base_dir, src))
            if not os.path.isfile(ap):
                # 找不到就保留原标签（兜底，图可能在别处）
                return tag
            ext = os.path.splitext(ap)[1].lower()
            if ext == ".svg":
                try:
                    svg = open(ap, encoding="utf-8").read()
                    cap = '<figcaption>%s</figcaption>' % html.escape(alt) if alt else ""
                    return '<div class="figure">%s%s</div>' % (svg, cap)
                except Exception:
                    return tag
            else:
                # png/jpg 等转 data URI 内嵌
                try:
                    data = open(ap, "rb").read()
                    b64 = base64.b64encode(data).decode("ascii")
                    mime = "image/png" if ext == ".png" else ("image/jpeg" if ext in (".jpg", ".jpeg") else "image")
                    cap = '<figcaption>%s</figcaption>' % html.escape(alt) if alt else ""
                    return '<div class="figure"><img src="data:%s;base64,%s"/>%s</div>' % (mime, b64, cap)
                except Exception:
                    return tag
        return re.sub(r"<img[^>]*>", repl, html_text)

    body = inline_imgs(body)
    return title, subtitle, toc, body


# ---------- 完整 HTML 外壳 ----------
CSS = """
@page { size: A4; margin: 16mm 14mm; }
* { box-sizing: border-box; }
body {
  font-family: -apple-system, "Segoe UI", "PingFang SC", "Microsoft YaHei", "Hiragino Sans GB", sans-serif;
  color: #1f2933; font-size: 15px; line-height: 1.75;
  max-width: 100%; margin: 0; padding: 0;
}
h1,h2,h3,h4 { color: #0b3d91; line-height: 1.3; break-after: avoid-page; }
h1 { font-size: 26px; border-bottom: 3px solid #2D7FF9; padding-bottom: 8px; margin-top: 0; }
h2 { font-size: 21px; border-left: 6px solid #FFB020; padding-left: 10px; margin-top: 28px; }
h3 { font-size: 17px; color: #13407a; }
h4 { font-size: 15px; color: #334; }
p { margin: 8px 0; }
a { color: #2D7FF9; text-decoration: none; }
code {
  font-family: "Cascadia Code", "Consolas", "SFMono-Regular", monospace;
  background: #f1f5f9; color: #b5341f; padding: 1px 5px; border-radius: 4px; font-size: 13.5px;
}
pre {
  background: #0f172a; color: #e2e8f0; padding: 14px 16px; border-radius: 8px;
  white-space: pre-wrap; overflow-wrap: anywhere; word-break: break-word;
  font-size: 13px; line-height: 1.55; break-inside: avoid;
  border: 1px solid #1e293b;
}
pre code { background: transparent; color: inherit; padding: 0; }
blockquote {
  border-left: 4px solid #2D7FF9; background: #f0f6ff; margin: 10px 0;
  padding: 8px 14px; color: #243b53; border-radius: 0 6px 6px 0;
}
table { border-collapse: collapse; width: 100%; margin: 12px 0; font-size: 13.5px; break-inside: avoid; }
th, td { border: 1px solid #cbd5e1; padding: 7px 10px; text-align: left; vertical-align: top; }
th { background: #e7f0ff; color: #0b3d91; }
tr:nth-child(even) td { background: #f8fafc; }
ul, ol { padding-left: 22px; margin: 8px 0; }
li { margin: 4px 0; }
.figure { text-align: center; margin: 14px 0; break-inside: avoid; }
.figure svg { max-width: 100%; height: auto; display: inline-block;
  background: #ffffff; border: 1px solid #e2e8f0; border-radius: 10px; padding: 8px; }
.figure img { max-width: 100%; height: auto; border-radius: 8px; }
figcaption { font-size: 12.5px; color: #64748b; margin-top: 6px; }
.toc { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px;
  padding: 14px 20px; margin: 18px 0; }
.toc > ul { list-style: none; padding-left: 0; }
.toc ul ul { padding-left: 18px; list-style: none; }
.toc a { color: #13407a; }
.cover { text-align: center; padding: 34px 0 6px; }
.cover .badge { display:inline-block; background:#2D7FF9; color:#fff; padding:4px 14px;
  border-radius: 999px; font-size: 13px; letter-spacing: 1px; }
.cover-title { font-size: 30px; color:#0b3d91; border:none; margin: 14px 0 8px;
  line-height: 1.25; break-after: avoid; }
.cover-sub { font-size: 13.5px; color:#475569; max-width: 90%; margin: 6px auto 0;
  line-height: 1.65; }
.pagebreak { break-before: page; }
hr { border: none; border-top: 1px solid #e2e8f0; margin: 18px 0; }
.footnote { color:#94a3b8; font-size: 12px; text-align:center; margin-top: 30px; }
@media print {
  body { font-size: 14px; }
  h2 { break-before: auto; }
}
"""

def build_html(title, subtitle, toc, body):
    safe_title = html.escape(title)
    safe_sub = html.escape(subtitle) if subtitle else ""
    sub_html = f'<p class="cover-sub">{safe_sub}</p>' if safe_sub else ""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{safe_title}</title>
<style>{CSS}</style>
</head>
<body>
<div class="cover">
  <div class="badge">AUTO TUTORIAL · 项目实战</div>
  <h1 class="cover-title">{safe_title}</h1>
  {sub_html}
</div>
{toc}
<hr>
{body}
<div class="footnote">本教程由 auto-tutorial-generator 生成 · 配图已内嵌 · 适配手机与打印</div>
</body>
</html>"""


# ---------- 主流程 ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", help="教程 Markdown 路径")
    ap.add_argument("--out", help="输出 PDF 路径（默认与 MD 同目录同名 .pdf）")
    ap.add_argument("--browser", default="auto", choices=["auto", "edge", "chrome"])
    ap.add_argument("--html-out", help="顺便导出中间 HTML（调试用）", default=None)
    args = ap.parse_args()

    md_path = os.path.abspath(args.input)
    if not os.path.isfile(md_path):
        print("ERROR: 找不到文件", md_path)
        sys.exit(1)
    base_dir = os.path.dirname(md_path)
    fallback_title = os.path.splitext(os.path.basename(md_path))[0].replace("-教程", "").replace("-演示", "")

    md_text = open(md_path, encoding="utf-8").read()
    title, subtitle, toc, body = md_to_html(md_text, base_dir, fallback_title)
    full_html = build_html(title, subtitle, toc, body)

    if args.html_out:
        open(args.html_out, "w", encoding="utf-8").write(full_html)
        print("HTML 已导出:", args.html_out)

    out_pdf = args.out or os.path.splitext(md_path)[0] + ".pdf"
    out_pdf = os.path.abspath(out_pdf)

    # 写临时 HTML（用 file:// 加载）
    tmp_html = os.path.splitext(md_path)[0] + "._tmp.html"
    open(tmp_html, "w", encoding="utf-8").write(full_html)

    browser = find_browser(args.browser)
    if not browser:
        print("ERROR: 未找到 Microsoft Edge / Google Chrome，无法生成 PDF。")
        print("请安装其一，或改用其他渲染方式。")
        os.remove(tmp_html)
        sys.exit(2)

    file_url = "file:///" + tmp_html.replace("\\", "/")
    cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        "--print-to-pdf=" + out_pdf,
        file_url,
    ]
    print("使用浏览器:", browser)
    def _cleanup(path):
        # best-effort：某些沙箱禁用删除，失败不影响 PDF 结果
        try:
            os.remove(path)
        except Exception:
            pass

    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
    except subprocess.TimeoutExpired:
        print("ERROR: 浏览器打印超时")
        _cleanup(tmp_html)
        sys.exit(3)
    _cleanup(tmp_html)

    if os.path.isfile(out_pdf) and os.path.getsize(out_pdf) > 1000:
        print("PDF 生成成功:", out_pdf, "(%d KB)" % (os.path.getsize(out_pdf) // 1024))
    else:
        print("ERROR: PDF 生成失败。浏览器输出:")
        print(r.stdout)
        print(r.stderr)
        sys.exit(4)


if __name__ == "__main__":
    main()
