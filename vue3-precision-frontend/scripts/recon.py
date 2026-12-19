#!/usr/bin/env python3
"""Vue 3 项目侦察：扫描项目根目录，输出技术栈画像（Markdown）。

用法:
    python recon.py <项目根目录> [--depth 3]

仅依赖标准库，跨平台。目的是在写任何样式前拿到客观事实，
避免"凭印象猜技术栈"导致的覆盖策略选错。
"""
import argparse
import json
import os
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

UI_LIBS = {
    "element-plus": ("Element Plus", "类名 .el-*，CSS 变量 --el-*，覆盖需 :deep"),
    "element-ui": ("Element UI (Vue2)", "类名 .el-*，Vue2 项目，注意组合式 API 不可用"),
    "naive-ui": ("Naive UI", "CSS-in-JS，优先 themeOverrides / --n-* 变量"),
    "ant-design-vue": ("Ant Design Vue", "类名 .ant-*，CSS 变量 --ant-*"),
    "vant": ("Vant (移动端)", "类名 .van-*，CSS 变量 --van-*"),
    "varlet": ("Varlet (移动端)", "类名 .var-*，CSS 变量 --var-*"),
    "@nutui/nutui": ("NutUI (移动端)", "类名 .nut-*"),
    "@arco-design/web-vue": ("Arco Design Vue", "类名 .arco-*"),
    "tdesign-vue-next": ("TDesign Vue Next", "类名 .t-*"),
    "view-ui-plus": ("View UI Plus", "类名 .ivu-*"),
    "vuetify": ("Vuetify", "类名 .v-*，自带布局系统"),
    "quasar": ("Quasar", "类名 .q-*，框架级约定"),
    "primevue": ("PrimeVue", "类名 .p-*，主题 CSS 独立引入"),
}

CSS_SOLUTIONS = {
    "tailwindcss": ("Tailwind", "层顺序 base<components<utilities，自定义类写进 @layer components"),
    "unocss": ("UnoCSS", "原子类 + shortcuts，自定义规则写进 uno.config"),
    "@unocss/core": ("UnoCSS", "同上"),
    "sass": ("SCSS", "检查是否有共享变量文件与 additionalData 注入"),
    "node-sass": ("SCSS (node-sass)", "同上，注意与 sass 不共存"),
    "less": ("Less", "检查 modifyVars / additionalData 注入"),
    "stylus": ("Stylus", "检查全局变量文件"),
    "postcss-px-to-viewport": ("postcss-px-to-viewport", "px 会被转成 vw，改尺寸需按设计稿 px 写"),
    "postcss-pxtorem": ("postcss-pxtorem", "px 会被转成 rem，注意根字号"),
}

BUILD_TOOLS = {
    "vite": "Vite",
    "@vitejs/plugin-vue": "Vite",
    "@vue/cli-service": "Vue CLI (webpack)",
    "webpack": "webpack",
    "nuxt": "Nuxt",
    "vitepress": "VitePress",
}

OTHER = {
    "vue-router": "Vue Router",
    "pinia": "Pinia",
    "vuex": "Vuex",
    "vue-i18n": "vue-i18n",
    "axios": "axios",
    "alova": "alova",
    "@vueuse/core": "VueUse",
    "echarts": "ECharts",
    "typescript": "TypeScript",
}

GLOBAL_STYLE_HINTS = (
    "index", "main", "global", "base", "reset", "normalize",
    "variables", "variable", "theme", "common", "app", "var",
)

STYLE_EXT = {".css", ".scss", ".sass", ".less", ".styl"}


def read_text(path, limit=None):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read() if limit is None else f.read(limit)
    except Exception:
        return ""


def load_package_json(root):
    p = os.path.join(root, "package.json")
    if not os.path.isfile(p):
        return None
    try:
        return json.loads(read_text(p))
    except Exception:
        return None


def detect_deps(pkg):
    deps = {}
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        deps.update(pkg.get(key, {}) or {})
    return deps


def find_alias(root):
    """从 vite.config / tsconfig / jsconfig 里抽取路径别名。"""
    aliases = []
    for name in ("vite.config.ts", "vite.config.js", "vite.config.mts"):
        txt = read_text(os.path.join(root, name))
        for m in re.finditer(r"""['"]\s*(@[\w-]+)\s*['"]\s*:\s*['"]([^'"]+)['"]""", txt):
            aliases.append(f"{m.group(1)} -> {m.group(2)}")
    for name in ("tsconfig.json", "jsconfig.json"):
        txt = read_text(os.path.join(root, name))
        # tsconfig 可能带注释，粗略去除
        txt = re.sub(r"//.*", "", txt)
        for m in re.finditer(r"""['"]\s*(@/\*|@[\w-]+/\*|@[\w-]+)\s*['"]\s*:\s*\[?\s*['"]([^'"]+)['"]""", txt):
            aliases.append(f"{m.group(1)} -> {m.group(2)}")
    return sorted(set(aliases))


def find_style_files(root, max_depth=4):
    found = []
    for base in ("src", "app", "web", "client", "."):
        start = os.path.join(root, base)
        if not os.path.isdir(start):
            continue
        for dirpath, dirnames, filenames in os.walk(start):
            dirnames[:] = [d for d in dirnames if d not in (
                "node_modules", ".git", "dist", "build", ".output", ".next", "coverage")]
            depth = os.path.relpath(dirpath, start).count(os.sep)
            if depth > max_depth:
                dirnames[:] = []
                continue
            for fn in filenames:
                if os.path.splitext(fn)[1].lower() in STYLE_EXT:
                    rel = os.path.relpath(os.path.join(dirpath, fn), root).replace("\\", "/")
                    found.append(rel)
        if base != ".":
            break
    return sorted(set(found))


def guess_global(rel):
    stem = os.path.splitext(os.path.basename(rel))[0].lower()
    if any(h in stem for h in GLOBAL_STYLE_HINTS):
        return True
    parts = rel.lower().split("/")
    return any(p in ("styles", "style", "theme", "assets") for p in parts[:-1])


def scan_global_pollution(root, files):
    """扫描全局样式文件里的裸标签规则、!important、id 选择器。"""
    hits = []
    for rel in files:
        if not guess_global(rel):
            continue
        txt = read_text(os.path.join(root, rel))
        if not txt:
            continue
        for i, line in enumerate(txt.splitlines(), 1):
            s = line.strip()
            if not s or s.startswith(("//", "/*", "*", "@")):
                continue
            if re.match(r"^[a-zA-Z][\w-]*\s*[,{]", s) and not s.startswith(("@", ".")):
                hits.append(f"{rel}:{i} 裸标签规则 `{s[:60]}`")
            elif "!important" in s:
                hits.append(f"{rel}:{i} !important `{s[:60]}`")
            elif re.match(r"^#[a-zA-Z][\w-]*\s*[,{ ]", s):
                hits.append(f"{rel}:{i} id 选择器 `{s[:60]}`")
    return hits


def count_components(root):
    n = 0
    dirs = set()
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in (
            "node_modules", ".git", "dist", "build", ".output")]
        for fn in filenames:
            if fn.endswith(".vue"):
                n += 1
                dirs.add(os.path.relpath(dirpath, root).replace("\\", "/"))
    return n, sorted(dirs)[:12]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root", nargs="?", default=".", help="项目根目录")
    ap.add_argument("--depth", type=int, default=4, help="样式文件扫描深度")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print(f"错误：目录不存在 {root}")
        return 1

    pkg = load_package_json(root)
    if not pkg:
        print(f"错误：{root} 下没有 package.json，请确认这是前端项目根目录")
        return 1

    deps = detect_deps(pkg)
    out = []
    out.append("# 项目画像（recon 自动生成）")
    out.append("")
    out.append(f"- 根目录：`{root}`")
    out.append(f"- 项目名称：{pkg.get('name', '(未命名)')}")

    vue_ver = deps.get("vue", "")
    out.append(f"- Vue 版本：{vue_ver or '(未声明)'}")

    build = [v for k, v in BUILD_TOOLS.items() if k in deps]
    out.append(f"- 构建工具：{', '.join(sorted(set(build))) or '(未识别)'}")

    ui = []
    for k, (name, tip) in UI_LIBS.items():
        if k in deps:
            ui.append(f"**{name}** — {tip}")
    out.append(f"- UI 组件库：{'; '.join(ui) or '无（手写样式）'}")

    css = []
    for k, (name, tip) in CSS_SOLUTIONS.items():
        if k in deps:
            css.append(f"**{name}** — {tip}")
    out.append(f"- CSS 方案：{'; '.join(css) or '原生 CSS'}")

    others = sorted({v for k, v in OTHER.items() if k in deps})
    out.append(f"- 其他：{', '.join(others) or '-'}")

    scripts = pkg.get("scripts", {}) or {}
    useful = {k: v for k, v in scripts.items()
              if any(t in k for t in ("dev", "serve", "build", "type", "lint", "preview"))}
    out.append(f"- 可用命令：{', '.join(f'`npm run {k}`' for k in sorted(useful)) or '(无)'}")

    aliases = find_alias(root)
    out.append(f"- 路径别名：{', '.join(f'`{a}`' for a in aliases) or '(未配置，用相对路径)'}")

    style_files = find_style_files(root, args.depth)
    globals_ = [f for f in style_files if guess_global(f)]
    out.append("")
    out.append("## 样式文件")
    out.append("")
    out.append(f"- 样式文件总数：{len(style_files)}")
    out.append(f"- **疑似全局样式（污染点优先排查）**：")
    for f in globals_[:15] or ["(无)"]:
        out.append(f"  - `{f}`")
    others_f = [f for f in style_files if f not in globals_]
    if others_f:
        out.append(f"- 组件级样式（前 10）：")
        for f in others_f[:10]:
            out.append(f"  - `{f}`")

    pollution = scan_global_pollution(root, globals_)
    out.append("")
    out.append("## 全局污染点预扫")
    out.append("")
    if pollution:
        out.append("以下位置是「改一处牵连一片」的高频元凶，动样式前务必先读：")
        out.append("")
        for h in pollution[:25]:
            out.append(f"- ⚠️ {h}")
        if len(pollution) > 25:
            out.append(f"- ... 另有 {len(pollution) - 25} 处")
    else:
        out.append("- 未发现裸标签规则 / !important / id 选择器，全局样式较干净")

    n, dirs = count_components(root)
    out.append("")
    out.append("## 组件分布")
    out.append("")
    out.append(f"- `.vue` 文件数：{n}")
    if dirs:
        out.append(f"- 主要目录：{', '.join('`' + d + '`' for d in dirs)}")

    out.append("")
    out.append("## 下一步")
    out.append("")
    out.append("1. 读 `src/main.ts` 确认全局样式引入顺序与 UI 库注册方式")
    out.append("2. 读上方「全局污染点」列出的文件，理解现有约束")
    out.append("3. 用 `npm run dev` / `npm run type-check` 确认项目当前能跑通（改动前的基线）")
    out.append("4. 定位目标组件后，往上读三层父容器的 display/overflow/height/position")

    print("\n".join(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
