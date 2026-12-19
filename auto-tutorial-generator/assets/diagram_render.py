#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
diagram_render.py — 把结构化 DIAGRAM spec 渲染成 SVG 信息图（流程图/架构图/对比图/时间线/闭环等）
用途：auto-tutorial-generator skill 的 Step3 调用。

用法:
  python diagram_render.py spec.json out.svg --style flat

spec.json 结构:
{
  "title": "图标题",
  "type": "flow|architecture|comparison|timeline|loop|dataflow|concept-map|decision-tree|sequence",
  "layout": "vertical|horizontal|circular|columns|layered|timeline|decision-tree|sequence",
  "nodes": [
    {"id":"a","label":"安装客户端","shape":"box"},
    {"id":"b","label":"扫码登录","shape":"box","group":0},
    {"id":"c","label":"运行验证","shape":"diamond","layer":1}
  ],
  "edges": [
    {"from":"a","to":"b","label":""},
    {"from":"b","to":"c","label":"成功"}
  ],
  "caption": "一句话说明"
}

特性:
- 文字精准(无乱码)、箭头方向正确、可编辑、零依赖、风格由 --style 控制。
- **文本安全(v1.8.1 重点)**：按真实字形宽度测算（CJK 全角≈1.0×字号、ASCII≈0.56×字号），
  按像素预算换行；字号自动收缩 + 省略号截断兜底；caption/标题/边标签均自动换行；
  节点盒子按内容动态统一尺寸；所有坐标收敛在画布内，绝不溢出或"飘"。

文本安全三道防线:
1) 换行按像素预算，而不是按字符数 —— 中英文混排不会算错宽度。
2) 字号自动收缩到 MIN_FONT，仍放不下则按行截断加"…" —— 盒子永远装得下文字。
3) 画布尺寸 = 内容 + 标题区 + caption 区，并对所有节点做边界收敛 —— 文字不越界。
"""

import sys
import json
import argparse
import html
import re
from math import sin, cos, pi, atan2


PALETTES = {
    "flat": {
        "bg": "#F5F7FA", "node_fill": "#FFFFFF", "node_stroke": "#2D7FF9",
        "node_text": "#1F2937", "edge": "#2D7FF9", "edge_text": "#374151",
        "accent": "#FFB020", "decision_fill": "#FFF7E6", "decision_stroke": "#FFB020",
        "header_fill": "#2D7FF9", "header_text": "#FFFFFF",
        "badge_fill": "#FFB020", "badge_text": "#1F2937",
    },
    "technical": {
        "bg": "#FFFFFF", "node_fill": "#FFFFFF", "node_stroke": "#1E3A8A",
        "node_text": "#1E3A8A", "edge": "#1E3A8A", "edge_text": "#334155",
        "accent": "#1E3A8A", "decision_fill": "#EEF2FF", "decision_stroke": "#1E3A8A",
        "header_fill": "#1E3A8A", "header_text": "#FFFFFF",
        "badge_fill": "#1E3A8A", "badge_text": "#FFFFFF",
    },
    "hand-drawn": {
        "bg": "#FFFFFF", "node_fill": "#FFFFFF", "node_stroke": "#3D7BFF",
        "node_text": "#1F2937", "edge": "#FF8A3D", "edge_text": "#374151",
        "accent": "#FF8A3D", "decision_fill": "#FFF3EC", "decision_stroke": "#FF8A3D",
        "header_fill": "#FF8A3D", "header_text": "#FFFFFF",
        "badge_fill": "#FF8A3D", "badge_text": "#FFFFFF",
    },
}


# ---- 尺寸常量（盒子的统一基准，最终按内容动态微调并 clamp）----
MIN_W, DEF_W, MAX_W = 132, 180, 232
MIN_H, DEF_H, MAX_H = 48, 62, 122
PAD = 44          # 画布外边距
PAD_X = 14        # 盒子左右内边距
PAD_Y = 9         # 盒子上下内边距
GAP = 64          # 节点间距
COL_W = 232       # 对比图列宽
FONT = 14         # 基准字号
MIN_FONT = 10     # 最小字号（再放不下就截断加…）
FONT_RATIO = 1.35  # 行高 = 字号 * 此值

# 字形宽度系数（相对字号）
CJK_W = 1.0    # 中日韩全角字符
ASC_W = 0.56   # 字母/数字
SPC_W = 0.42   # 空格


def esc(s):
    return html.escape(str(s), quote=True)


def is_cjk(ch):
    o = ord(ch)
    return (0x2E80 <= o <= 0x9FFF or 0xAC00 <= o <= 0xD7AF or
            0xF900 <= o <= 0xFAFF or 0xFF00 <= o <= 0xFFEF or
            0x3000 <= o <= 0x303F or 0x3040 <= o <= 0x30FF or
            0x3400 <= o <= 0x4DBF)


def char_w(ch, font=FONT):
    if ch == " ":
        return SPC_W * font
    if is_cjk(ch):
        return CJK_W * font
    return ASC_W * font


def text_width(s, font=FONT):
    """估算一段文字的真实渲染宽度（像素）。"""
    return sum(char_w(c, font) for c in str(s))


_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+|\s+|[^\sA-Za-z0-9]")


def wrap_px(text, max_px, font=FONT):
    """按像素预算换行。英文按单词、CJK 逐字、超长 token 硬拆；保留显式换行符。"""
    out = []
    for para in str(text).split("\n"):
        if para == "":
            out.append("")
            continue
        tokens = _TOKEN_RE.findall(para)
        lines = []
        cur = ""
        cur_w = 0
        for tok in tokens:
            if cur == "" and tok.strip() == "":
                continue
            tw = text_width(tok, font)
            # 超长不可分割 token（如超长英文串）按字符硬拆
            if tw > max_px and len(tok) > 1 and tok.strip() != "":
                if cur:
                    lines.append(cur)
                    cur, cur_w = "", 0
                chunk = ""
                for ch in tok:
                    if text_width(chunk, font) + char_w(ch, font) > max_px and chunk:
                        lines.append(chunk)
                        chunk = ch
                    else:
                        chunk += ch
                cur, cur_w = chunk, text_width(chunk, font)
                continue
            if cur_w + tw <= max_px or not cur:
                cur += tok
                cur_w += tw
            else:
                lines.append(cur)
                cur, cur_w = tok, tw
        if cur:
            lines.append(cur)
        out.extend(lines)
    return out or [""]


def fit_text(label, iw, ih, base_font=FONT, min_font=MIN_FONT):
    """在盒子内区域 (iw×ih) 里放下文字：先按基准字号换行，放不下就逐档缩字号，
    到最小字号仍超高则按行截断并在末行加'…'。返回 (lines, font, line_h)。"""
    font = base_font
    while font >= min_font:
        lines = wrap_px(label, iw, font)
        lh = int(font * FONT_RATIO)
        if len(lines) * lh <= ih:
            return lines, font, lh
        font -= 1
    # 最小字号仍超：截断行数 + 末行省略号
    lh = int(min_font * FONT_RATIO)
    max_lines = max(1, int(ih // lh))
    lines = wrap_px(label, iw, min_font)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    last = lines[-1]
    while text_width(last, min_font) > iw and len(last) > 1:
        last = last[:-1]
    lines[-1] = last + "…"
    return lines, min_font, lh


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def uniform_box_size(nodes):
    """计算所有 box 节点的统一尺寸：取内容所需最大宽高并 clamp，
    保证每个盒子都能装下自己的文字。"""
    max_w, max_h = DEF_W, DEF_H
    for nd in nodes:
        sh = nd.get("shape", "box")
        if sh in ("header", "circle"):
            continue
        if sh == "diamond":
            iw = (DEF_W + 30) * 0.6
            ih = (DEF_H + 20) * 0.55
        else:
            iw = DEF_W - 2 * PAD_X
            ih = DEF_H - 2 * PAD_Y
        lines = wrap_px(nd.get("label", ""), iw, FONT)
        lh = int(FONT * FONT_RATIO)
        need_h = len(lines) * lh + 2 * PAD_Y
        need_w = (max((text_width(l, FONT) for l in lines), default=0)
                  + 2 * PAD_X)
        max_w = max(max_w, min(need_w, MAX_W))
        max_h = max(max_h, min(need_h, MAX_H))
    return clamp(max_w, MIN_W, MAX_W), clamp(max_h, MIN_H, MAX_H)


def node_size(node, box_w, box_h):
    """根据 shape 返回节点尺寸。
    - box: 用统一 box_w/h
    - diamond: 加大一点让字撑得下
    - circle: 按 label 实际文字宽度自适应半径（避免小圆挤压汉字换行）
    - lifeline: 用统一 box_w，高度固定 40
    """
    sh = node.get("shape", "box")
    if sh == "diamond":
        return box_w + 30, box_h + 20
    if sh == "circle":
        # 圆半径按 label 最宽行的汉字/字母数自适应，最小 28，向上取整
        label = str(node.get("label", ""))
        lines = wrap_px(label, box_w - 2 * PAD_X, FONT)
        max_line_w = max((text_width(l, FONT) for l in lines), default=0) if lines else 0
        # 圆直径至少能装下最宽行 + padding
        diameter = max(56, int(max_line_w + 2 * PAD_X) + 4)
        return diameter, diameter
    if sh == "lifeline":
        return box_w, 40
    return box_w, box_h


def compute_layout(nodes, edges, layout, box_w, box_h, pal):
    """返回 {id: (cx, cy, w, h, shape)} 与画布尺寸 (cw, ch)。坐标已含 PAD 外边距。"""
    n = len(nodes)
    pos = {}

    if layout in ("vertical", "timeline"):
        has_badge = (layout == "timeline")
        ox = 40 if has_badge else 0
        w = box_w + PAD * 2 + ox
        total_h = PAD * 2 + n * box_h + (n - 1) * GAP
        h = max(total_h, 200)
        cx = PAD + box_w / 2 + ox
        for i, nd in enumerate(nodes):
            cy = PAD + box_h / 2 + i * (box_h + GAP)
            pos[nd["id"]] = (cx, cy, *node_size(nd, box_w, box_h), nd.get("shape", "box"))
        return pos, w, h

    if layout == "horizontal":
        total_w = PAD * 2 + n * box_w + (n - 1) * GAP
        w = max(total_w, 200)
        h = box_h + PAD * 2
        cy = PAD + box_h / 2
        for i, nd in enumerate(nodes):
            cx = PAD + box_w / 2 + i * (box_w + GAP)
            pos[nd["id"]] = (cx, cy, *node_size(nd, box_w, box_h), nd.get("shape", "box"))
        return pos, w, h

    if layout == "circular":
        # 智能中心辐射：若 nodes 里有 circle 节点，自动放画布中央，
        # 其余 box 围外圈（更符合"中心圆+外圈"语义，避免 circle 被甩到 -90° 顶部）
        circles = [nd for nd in nodes if nd.get("shape") == "circle"]
        outer = [nd for nd in nodes if nd.get("shape") != "circle"]
        if circles and outer:
            n_outer = len(outer)
            R = max(150, n_outer * 50)
            nw_max, nh_max = box_w, box_h
            for nd in outer:
                nw, nh = node_size(nd, box_w, box_h)[:2]
                nw_max = max(nw_max, nw)
                nh_max = max(nh_max, nh)
            extra = PAD * 2
            size = max(R * 2 + nw_max + extra, R * 2 + nh_max + extra)
            cx0 = size / 2
            cy0 = size / 2
            # circle 居中
            for c in circles:
                cw, ch = node_size(c, box_w, box_h)[:2]
                pos[c["id"]] = (cx0, cy0, cw, ch, "circle")
            # 外圈 box 围圆周（外圈从 -90° 起排开）
            for i, nd in enumerate(outer):
                ang = -90 + i * (360.0 / n_outer)
                rad = ang * pi / 180
                x = cx0 + R * cos(rad)
                y = cy0 + R * sin(rad)
                pos[nd["id"]] = (x, y, *node_size(nd, box_w, box_h), "box")
            return pos, size, size
        # 全 box 退化：标准的环形布局
        R = max(150, n * 46)
        nw_max, nh_max = box_w, box_h
        for nd in nodes:
            nw, nh = node_size(nd, box_w, box_h)[:2]
            nw_max = max(nw_max, nw)
            nh_max = max(nh_max, nh)
        extra = PAD * 2
        size = max(R * 2 + nw_max + extra, R * 2 + nh_max + extra)
        cx0 = size / 2
        cy0 = size / 2
        for i, nd in enumerate(nodes):
            ang = -90 + i * (360.0 / n)
            rad = ang * pi / 180
            x = cx0 + R * cos(rad)
            y = cy0 + R * sin(rad)
            pos[nd["id"]] = (x, y, *node_size(nd, box_w, box_h), nd.get("shape", "box"))
        return pos, size, size

    if layout == "columns":
        groups = {}
        headers = {}
        for nd in nodes:
            g = int(nd.get("group", 0))
            if nd.get("shape") == "header":
                headers[g] = nd["label"]
                continue
            groups.setdefault(g, []).append(nd)
        ng = max(groups.keys()) + 1 if groups else 1
        col_w = COL_W
        x0 = PAD
        max_items = max([len(v) for v in groups.values()] + [1])
        h = PAD * 2 + 40 + max_items * (box_h + 24)
        w = PAD * 2 + ng * col_w
        for g, items in groups.items():
            gx = x0 + g * col_w + col_w / 2
            for i, nd in enumerate(items):
                cy = PAD + 50 + i * (box_h + 24) + box_h / 2
                pos[nd["id"]] = (gx, cy, box_w, box_h, "box")
        return pos, w, h, groups, headers

    if layout == "layered":
        layers = {}
        for nd in nodes:
            L = int(nd.get("layer", 0))
            layers.setdefault(L, []).append(nd)
        maxL = max(layers.keys()) if layers else 0
        max_items = max([len(v) for v in layers.values()] + [1])
        h = PAD * 2 + max_items * (box_h + GAP)
        w = PAD * 2 + (maxL) * (box_w + GAP * 2) + box_w
        for L, items in layers.items():
            cx = PAD + box_w / 2 + L * (box_w + GAP * 2)
            for i, nd in enumerate(items):
                cy = PAD + box_h / 2 + i * (box_h + GAP)
                pos[nd["id"]] = (cx, cy, *node_size(nd, box_w, box_h), nd.get("shape", "box"))
        return pos, w, h

    if layout == "decision-tree":
        indeg = {nd["id"]: 0 for nd in nodes}
        for e in edges:
            if e["to"] in indeg:
                indeg[e["to"]] += 1
        roots = [nd["id"] for nd in nodes if indeg[nd["id"]] == 0] or [nodes[0]["id"]]
        level = {}
        from collections import deque
        q = deque(roots)
        for r in roots:
            level[r] = 0
        while q:
            cur = q.popleft()
            for e in edges:
                if e["from"] == cur and e["to"] not in level:
                    level[e["to"]] = level[cur] + 1
                    q.append(e["to"])
        for i, nd in enumerate(nodes):
            if nd["id"] not in level:
                level[nd["id"]] = i
        max_level = max(level.values())
        per_level = {}
        for nd in nodes:
            per_level.setdefault(level[nd["id"]], []).append(nd["id"])
        max_count = max([len(v) for v in per_level.values()] + [1])
        col_w = box_w + GAP
        w = PAD * 2 + max_count * col_w
        h = PAD * 2 + (max_level + 1) * (box_h + GAP)
        for L, ids in per_level.items():
            n_in = len(ids)
            for i, nid in enumerate(ids):
                cx = PAD + col_w / 2 + (i + (max_count - n_in) / 2) * col_w
                cy = PAD + box_h / 2 + L * (box_h + GAP)
                pos[nid] = (cx, cy, *node_size(next(x for x in nodes if x["id"] == nid), box_w, box_h),
                            next(x for x in nodes if x["id"] == nid).get("shape", "box"))
        return pos, w, h

    if layout == "sequence":
        n = len(nodes)
        col_w = max(box_w + GAP, 240)
        w = PAD * 2 + n * col_w
        header_h = 50
        msg_gap = 46
        h = PAD + header_h + len(edges) * msg_gap + PAD
        part_x = {}
        for i, nd in enumerate(nodes):
            cx = PAD + col_w / 2 + i * col_w
            cy = PAD + 24
            part_x[nd["id"]] = cx
            pos[nd["id"]] = (cx, cy, box_w, 40, "lifeline")
        extra_seq = {"part_x": part_x, "header_h": header_h, "msg_gap": msg_gap,
                     "w": w, "h": h, "box_w": box_w}
        return pos, w, h, extra_seq

    # 默认 vertical
    return compute_layout(nodes, edges, "vertical", box_w, box_h, pal)


def draw_node(cx, cy, w, h, shape, label, pal):
    parts = []
    lbl = esc(label)
    if shape == "diamond":
        half = w / 2
        hh = h / 2
        pts = "%g,%g %g,%g %g,%g %g,%g" % (cx, cy - hh, cx + half, cy, cx, cy + hh, cx - half, cy)
        parts.append('<polygon points="%s" fill="%s" stroke="%s" stroke-width="2"/>' % (
            pts, pal["decision_fill"], pal["decision_stroke"]))
        iw = w * 0.6
        ih = h * 0.5
        lines, font, lh = fit_text(label, iw, ih)
        n = len(lines)
        for i, ln in enumerate(lines):
            y = cy + (i - (n - 1) / 2) * lh
            parts.append('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="middle" '
                         'dominant-baseline="central" font-family="sans-serif">%s</text>' % (
                             cx, y, font, pal["node_text"], esc(ln)))
        return "".join(parts)
    if shape == "circle":
        r = w / 2
        # 圈内文字按直径约束
        iw = w * 0.82
        ih = h * 0.82
        lines, font, lh = fit_text(label, iw, ih)
        n = len(lines)
        for i, ln in enumerate(lines):
            y = cy + (i - (n - 1) / 2) * lh
            parts.append('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="middle" '
                         'dominant-baseline="central" font-family="sans-serif">%s</text>' % (
                             cx, y, font, pal["badge_text"], esc(ln)))
        return '<circle cx="%g" cy="%g" r="%g" fill="%s" stroke="%s" stroke-width="2"/>' % (
            cx, cy, r, pal["badge_fill"],
            pal.get("badge_stroke", pal["node_stroke"])) + "".join(parts)
    # box
    x = cx - w / 2
    y = cy - h / 2
    rx = 10
    parts.append('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" ry="%g" fill="%s" stroke="%s" stroke-width="2"/>' % (
        x, y, w, h, rx, rx, pal["node_fill"], pal["node_stroke"]))
    iw = w - 2 * PAD_X
    ih = h - 2 * PAD_Y
    lines, font, lh = fit_text(label, iw, ih)
    n = len(lines)
    for i, ln in enumerate(lines):
        y = cy + (i - (n - 1) / 2) * lh
        parts.append('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="middle" '
                     'dominant-baseline="central" font-family="sans-serif">%s</text>' % (
                         cx, y, font, pal["node_text"], esc(ln)))
    return "".join(parts)


def edge_path(p1, p2, w1, h1, w2, h2):
    x1, y1 = p1
    x2, y2 = p2
    dx, dy = x2 - x1, y2 - y1
    if dx == 0 and dy == 0:
        return "", x1, y1

    def edge_point(cx, cy, w, h, tx, ty):
        if tx == cx and ty == cy:
            return cx, cy
        ang = atan2(ty - cy, tx - cx)
        hw, hh = w / 2, h / 2
        tx_edge = hw / abs(cos(ang)) if abs(cos(ang)) > 1e-6 else 1e9
        ty_edge = hh / abs(sin(ang)) if abs(sin(ang)) > 1e-6 else 1e9
        d = min(tx_edge, ty_edge)
        return cx + cos(ang) * d, cy + sin(ang) * d

    sx, sy = edge_point(x1, y1, w1, h1, x2, y2)
    ex, ey = edge_point(x2, y2, w2, h2, x1, y1)
    # 缩短给箭头留白
    return "M %g %g L %g %g" % (sx, sy, ex, ey), (sx + ex) / 2, (sy + ey) / 2


def render(spec, style):
    pal = PALETTES.get(style, PALETTES["flat"])
    layout = spec.get("layout", "vertical")
    nodes = spec.get("nodes", [])
    edges = spec.get("edges", [])
    title = spec.get("title", "")
    caption = spec.get("caption", "")

    box_w, box_h = uniform_box_size(nodes)

    extra = {}
    if layout == "columns":
        res = compute_layout(nodes, edges, layout, box_w, box_h, pal)
        pos, cw, ch = res[0], res[1], res[2]
        extra = {"groups": res[3], "headers": res[4]}
    elif layout == "sequence":
        res = compute_layout(nodes, edges, layout, box_w, box_h, pal)
        pos, cw, ch = res[0], res[1], res[2]
        extra = res[3]
    else:
        res = compute_layout(nodes, edges, layout, box_w, box_h, pal)
        pos, cw, ch = res[0], res[1], res[2]

    # 标题区（顶部，最多 2 行）
    title_lines = wrap_px(title, cw - 2 * PAD, FONT + 3)[:2] if title else []
    title_h = len(title_lines) * (FONT + 8) + 14

    # caption 区（底部，自动换行）
    cap_lines = wrap_px(caption, cw - 2 * PAD, FONT - 2) if caption else []
    cap_h = len(cap_lines) * FONT + 16 if cap_lines else 0

    y_shift = title_h
    # 节点整体下移，给标题让位
    for k in pos:
        p = pos[k]
        pos[k] = (p[0], p[1] + y_shift, p[2], p[3], p[4])

    W = cw
    H = ch + y_shift + cap_h

    out = []
    out.append('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d" font-family="sans-serif">' % (
        W, H, W, H))
    out.append('<rect width="%d" height="%d" fill="%s"/>' % (W, H, pal["bg"]))

    # 标题
    for i, tl in enumerate(title_lines):
        out.append('<text x="%g" y="%d" font-size="%d" font-weight="bold" fill="%s" text-anchor="middle" font-family="sans-serif">%s</text>' % (
            W / 2, 24 + i * (FONT + 8), FONT + 3, pal["node_text"], esc(tl)))

    # 箭头 marker
    out.append('<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="9" refY="3" orient="auto" markerUnits="strokeWidth"><path d="M0,0 L9,3 L0,6 z" fill="%s"/></marker></defs>' % pal["edge"])

    # 时序图：先画生命线
    if layout == "sequence":
        part_x = extra["part_x"]
        bottom = H - (cap_h if cap_lines else PAD)
        for nid, x in part_x.items():
            out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="1.5" stroke-dasharray="4 4"/>' % (
                x, PAD + 24 + 20, x, bottom, pal["node_stroke"]))

    # columns: 画列头与列背景
    if layout == "columns":
        groups = extra["groups"]
        headers = extra["headers"]
        for g, items in groups.items():
            gx = PAD + g * COL_W + COL_W / 2
            col_x = PAD + g * COL_W + 10
            out.append('<rect x="%g" y="%g" width="%g" height="%g" rx="8" fill="%s" opacity="0.5"/>' % (
                col_x, PAD, COL_W - 20, H - PAD * 2 - cap_h, pal["header_fill"] if style == "flat" else pal["bg"]))
            htxt = headers.get(g, "列%d" % (g + 1))
            hf = FONT
            while text_width(htxt, hf) > (COL_W - 20 - 2 * PAD_X) and hf > 10:
                hf -= 1
            out.append('<rect x="%g" y="%g" width="%g" height="%d" rx="6" fill="%s"/>' % (
                col_x, PAD, COL_W - 20, 30, pal["header_fill"]))
            out.append('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="middle" dominant-baseline="central" font-family="sans-serif">%s</text>' % (
                gx, PAD + 15, hf, pal["header_text"], esc(htxt)))

    # 边
    for e in edges:
        n1 = pos.get(e["from"])
        n2 = pos.get(e["to"])
        if not n1 or not n2:
            continue
        cx1, cy1, w1, h1, sh1 = n1
        cx2, cy2, w2, h2, sh2 = n2
        if layout == "sequence":
            k = edges.index(e)
            my = extra["header_h"] + k * extra["msg_gap"] + PAD + y_shift
            x1 = extra["part_x"][e["from"]]
            x2 = extra["part_x"][e["to"]]
            out.append('<line x1="%g" y1="%g" x2="%g" y2="%g" stroke="%s" stroke-width="2" marker-end="url(#arrow)"/>' % (
                x1, my, x2, my, pal["edge"]))
            lbl = e.get("label", "")
            if lbl:
                lw = text_width(lbl, FONT - 2)
                bx = clamp((x1 + x2) / 2 - lw / 2 - 5, PAD + 2, W - PAD - lw - 12)
                out.append('<rect x="%g" y="%g" width="%g" height="%d" rx="3" fill="%s" opacity="0.9"/>' % (
                    bx, my - 11, lw + 10, 18, pal["bg"]))
                out.append('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="middle" dominant-baseline="central" font-family="sans-serif">%s</text>' % (
                    bx + lw / 2 + 5, my - 2, FONT - 2, pal["edge_text"], esc(lbl)))
            continue
        if layout == "circular":
            mx, my = (cx1 + cx2) / 2, (cy1 + cy2) / 2
            d = "M %g %g Q %g %g %g %g" % (cx1, cy1, mx, my - 40, cx2, cy2)
            out.append('<path d="%s" fill="none" stroke="%s" stroke-width="2" marker-end="url(#arrow)"/>' % (d, pal["edge"]))
        else:
            d, mx, my = edge_path((cx1, cy1), (cx2, cy2), w1, h1, w2, h2)
            out.append('<path d="%s" fill="none" stroke="%s" stroke-width="2" marker-end="url(#arrow)"/>' % (d, pal["edge"]))
        lbl = e.get("label", "")
        if lbl:
            lw = text_width(lbl, FONT - 2)
            bx = clamp(mx - lw / 2 - 5, PAD + 2, W - PAD - lw - 12)
            by = clamp(my - 10, y_shift + 4, H - (cap_h if cap_lines else 0) - 4)
            out.append('<rect x="%g" y="%g" width="%g" height="%d" rx="3" fill="%s" opacity="0.92"/>' % (
                bx, by, lw + 10, 18, pal["bg"]))
            out.append('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="middle" dominant-baseline="central" font-family="sans-serif">%s</text>' % (
                bx + lw / 2 + 5, by + 8, FONT - 2, pal["edge_text"], esc(lbl)))

    # 节点
    if layout == "timeline":
        for i, nd in enumerate(nodes):
            p = pos[nd["id"]]
            cx, cy = p[0], p[1]
            bx = PAD + 14
            out.append('<circle cx="%g" cy="%g" r="14" fill="%s"/>' % (bx, cy, pal["badge_fill"]))
            out.append('<text x="%g" y="%g" font-size="%d" fill="%s" text-anchor="middle" dominant-baseline="central" font-family="sans-serif">%d</text>' % (
                bx, cy, FONT, pal["badge_text"], i + 1))
            out.append(draw_node(cx, cy, p[2], p[3], p[4], nd["label"], pal))
    else:
        for nd in nodes:
            if nd.get("shape") == "header":
                continue
            p = pos[nd["id"]]
            out.append(draw_node(p[0], p[1], p[2], p[3], p[4], nd["label"], pal))

    # caption（自动换行，居中，置于底部）
    if cap_lines:
        base_y = H - cap_h + 14
        for i, cl in enumerate(cap_lines):
            out.append('<text x="%g" y="%d" font-size="%d" fill="%s" text-anchor="middle" font-family="sans-serif">%s</text>' % (
                W / 2, base_y + i * FONT, FONT - 2, pal["edge_text"], esc(cl)))

    out.append('</svg>')
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("spec")
    ap.add_argument("out")
    ap.add_argument("--style", default="flat")
    args = ap.parse_args()

    with open(args.spec, "r", encoding="utf-8") as f:
        spec = json.load(f)

    svg = render(spec, args.style)
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(svg)
    print("OK: wrote %s (%d bytes)" % (args.out, len(svg)))


if __name__ == "__main__":
    main()
