#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
worksheet_html.py —— AI 私教系统的"零依赖交互伴侣"

把 AI 生成的 worksheet_*.md（含 `> 【作答区】` 与 `> 【疑惑追问】` 占位）渲染成
一个自包含 HTML 表单，用户可在浏览器里直接填写，并回写 markdown：

  python worksheet_html.py <worksheet.md>

生成同目录下的 <worksheet>.html。浏览器打开后：
  - 在「作答区」文本框写答案、「疑惑追问」框写没懂的地方；
  - 点「保存」：Chrome/Edge 用 File System Access API 直接覆盖原 md；
    其他浏览器 / 从 file:// 打开时，自动下载 `<stem>_已填.md` 并复制
    答案到剪贴板，用户把文件放回工作区或粘贴进聊天框即可。
AI 始终以 markdown 为唯一事实源，HTML 只是更好看的填写界面。

不依赖任何第三方库（仅标准库）。
"""

import sys
import os
import re
import json

# 两种可填写占位：行首 `> 【作答区】...` 与 `> 【疑惑追问】...`
ANSWER_RE = re.compile(r'^\s*>\s*【作答区】.*$')
DOUBT_RE = re.compile(r'^\s*>\s*【疑惑追问】.*$')


def parse(md_text):
    lines = md_text.split('\n')
    slot_kinds = []   # 与渲染顺序对应的类型：'answer' / 'doubt'
    rendered = []
    for ln in lines:
        if ANSWER_RE.match(ln):
            sid = len(slot_kinds)
            slot_kinds.append('answer')
            rendered.append(
                f'<div class="slot">'
                f'<label class="slot-label">✏️ 作答区（填写后保存）</label>'
                f'<textarea data-slot="{sid}" rows="3" placeholder="在此写下你的回答 / 选择 / 思路…"></textarea>'
                f'</div>'
            )
        elif DOUBT_RE.match(ln):
            sid = len(slot_kinds)
            slot_kinds.append('doubt')
            rendered.append(
                f'<div class="slot slot-doubt">'
                f'<label class="slot-label">💭 疑惑追问（写下你还没懂的地方，AI 读回时会一并解答）</label>'
                f'<textarea data-slot="{sid}" rows="2" placeholder="这一步还有哪没懂？把卡住的点写下来…"></textarea>'
                f'</div>'
            )
        else:
            t = _esc(ln)
            if ln.startswith('## '):
                rendered.append(f'<h2>{_esc(ln[3:])}</h2>')
            elif ln.startswith('# '):
                rendered.append(f'<h1>{_esc(ln[2:])}</h1>')
            elif ln.startswith('- '):
                rendered.append(f'<div class="li">• {_esc(ln[2:])}</div>')
            elif ln.startswith('> '):
                rendered.append(f'<div class="quote">{_esc(ln[2:])}</div>')
            elif ln.strip() == '':
                rendered.append('<div class="blank"></div>')
            else:
                rendered.append(f'<div class="md">{t}</div>')
    return '\n'.join(rendered), slot_kinds


def _esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def build_html(md_path):
    with open(md_path, encoding='utf-8') as f:
        md = f.read()
    body, slot_kinds = parse(md)
    stem = os.path.splitext(os.path.basename(md_path))[0]
    orig_name = os.path.basename(md_path)

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(stem)} · AI 私教工作表</title>
<style>
  :root {{ --bg:#fafafa; --card:#fff; --ink:#1f2328; --muted:#6b7280;
          --line:#e5e7eb; --accent:#2563eb; --accent-soft:#eff6ff; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
         font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",
         "PingFang SC","Microsoft YaHei",sans-serif; line-height:1.7; }}
  .wrap {{ max-width:780px; margin:0 auto; padding:28px 20px 80px; }}
  h1 {{ font-size:24px; margin:0 0 6px; }}
  h2 {{ font-size:18px; margin:22px 0 8px; border-left:4px solid var(--accent);
        padding-left:10px; }}
  .md {{ white-space:pre-wrap; margin:6px 0; }}
  .li {{ margin:4px 0 4px 18px; }}
  .quote {{ white-space:pre-wrap; margin:6px 0; padding:6px 12px;
            background:var(--accent-soft); border-radius:8px; color:#1e40af; }}
  .blank {{ height:8px; }}
  .slot {{ margin:14px 0; padding:12px; background:var(--card);
           border:1px solid var(--line); border-radius:10px; }}
  .slot-label {{ display:block; font-size:13px; color:var(--muted);
                margin-bottom:6px; }}
  .slot-doubt {{ border-left:3px solid #f59e0b; background:#fffdf5; }}
  .slot-doubt .slot-label {{ color:#b45309; }}
  textarea {{ width:100%; border:1px solid var(--line); border-radius:8px;
              padding:10px; font:inherit; resize:vertical; background:#fff; }}
  textarea:focus {{ outline:2px solid var(--accent); border-color:var(--accent); }}
  .bar {{ position:sticky; top:0; z-index:10; background:rgba(250,250,250,.92);
          backdrop-filter:blur(6px); padding:12px 0; border-bottom:1px solid var(--line); }}
  .bar-inner {{ max-width:780px; margin:0 auto; padding:0 20px;
                display:flex; gap:10px; align-items:center; }}
  button {{ background:var(--accent); color:#fff; border:0; border-radius:8px;
            padding:9px 16px; font:inherit; cursor:pointer; }}
  button.ghost {{ background:#fff; color:var(--accent); border:1px solid var(--accent); }}
  #status {{ font-size:13px; color:var(--muted); }}
</style>
</head>
<body>
  <div class="bar"><div class="bar-inner">
    <button id="saveBtn">保存并回写</button>
    <button id="copyBtn" class="ghost">复制答案</button>
    <span id="status">填写后点「保存」即可让 AI 读回</span>
  </div></div>
  <div class="wrap">
    {body}
  </div>
<script>
const ORIGINAL_MD = {json.dumps(md, ensure_ascii=False)};
const SLOTS = {json.dumps(slot_kinds, ensure_ascii=False)};
const ORIG_NAME = {json.dumps(orig_name, ensure_ascii=False)};
const ORIG_STEM = {json.dumps(stem, ensure_ascii=False)};
const SLOT_TEST = />(?:\\s*【作答区】|\\s*【疑惑追问】)/;

function buildFilled() {{
  const lines = ORIGINAL_MD.split('\\n');
  let ptr = 0;
  return lines.map(ln => {{
    if (SLOT_TEST.test(ln) && ptr < SLOTS.length) {{
      const ta = document.querySelector('textarea[data-slot="'+ptr+'"]');
      const ans = ta ? ta.value : '';
      const kind = SLOTS[ptr];
      const prefix = kind === 'doubt' ? '> 我的疑惑：' : '> 我的回答：';
      ptr++;
      return prefix + ans.split('\\n').join('\\n> ');
    }}
    return ln;
  }}).join('\\n');
}}

function download(name, text) {{
  const blob = new Blob([text], {{type:'text/markdown;charset=utf-8'}});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  URL.revokeObjectURL(a.href);
}}

function copyToClipboard(text) {{
  if (navigator.clipboard) navigator.clipboard.writeText(text).catch(()=>{{}});
}}

async function save() {{
  const filled = buildFilled();
  if (window.showSaveFilePicker) {{
    try {{
      const handle = await window.showSaveFilePicker({{suggestedName: ORIG_NAME}});
      const w = await handle.createWritable();
      await w.write(filled);
      await w.close();
      setStatus('✅ 已直接回写 ' + ORIG_NAME + '（AI 现在可以读回）');
      return;
    }} catch (e) {{ /* 用户取消或非安全上下文，走回退 */ }}
  }}
  download(ORIG_STEM + '_已填.md', filled);
  copyToClipboard(filled);
  setStatus('⬇️ 已下载 ' + ORIG_STEM + '_已填.md 并复制答案 — 放回工作区或粘贴到聊天框即可让 AI 读回');
}}

function setStatus(s) {{ document.getElementById('status').textContent = s; }}
document.getElementById('saveBtn').addEventListener('click', save);
document.getElementById('copyBtn').addEventListener('click', () => {{
  copyToClipboard(buildFilled());
  setStatus('📋 答案已复制到剪贴板，可直接粘贴到聊天框');
}});
</script>
</body>
</html>
"""
    return html


def main():
    if len(sys.argv) < 2:
        print("用法: python worksheet_html.py <worksheet.md>")
        sys.exit(1)
    md_path = sys.argv[1]
    if not os.path.isfile(md_path):
        print("找不到文件:", md_path)
        sys.exit(1)
    out_html = os.path.splitext(md_path)[0] + ".html"
    html = build_html(md_path)
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(html)
    print("已生成:", out_html)
    print("在浏览器打开填写，点「保存」即可回写 markdown。")


if __name__ == "__main__":
    main()
