#!/usr/bin/env python3
"""核活候选技术：版本、活跃度、License、体积、是否归档。

用法:
    python check_pkg.py dragula sortablejs @dnd-kit/core
    python check_pkg.py --maven com.baomidou:mybatis-plus-core
    python check_pkg.py --pypi pandas
    python check_pkg.py moment --brief

输出每个包一行结论: 版本 / 距今月数 / 周下载 / License / 依赖数 / 判定
判定: PASS 通过 | WARN 警惕 | REJECT 否决(已死/废弃) | LICENSE 授权提醒 | UNKNOWN 未核实

依赖: 仅 Python 标准库 + 网络。任何一项查询失败都降级为 UNKNOWN，不中断。
"""

import argparse
import json
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

UA = {"User-Agent": "tech-intent-translator/1.0"}
TIMEOUT = 12
RISK_LICENSE = {"GPL", "AGPL", "SSPL", "LGPL", "CC-BY-NC", "BUSL"}


# 官方源在部分网络下不可达，逐源回退
NPM_SOURCES = ["https://registry.npmjs.org", "https://registry.npmmirror.com"]
MAVEN_SOURCES = [
    "https://repo1.maven.org/maven2",
    "https://maven.aliyun.com/repository/public",
]


def fetch_json(url):
    """url 可为单个字符串，或候选源列表（逐个尝试直到成功）"""
    urls = [url] if isinstance(url, str) else list(url)
    for u in urls:
        try:
            req = urllib.request.Request(u, headers=UA)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except Exception:
            continue
    return None


def fetch_text(urls):
    for u in urls if not isinstance(urls, str) else [urls]:
        try:
            req = urllib.request.Request(u, headers=UA)
            with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
                return resp.read().decode("utf-8", "replace")
        except Exception:
            continue
    return None


def months_since(iso_or_ms):
    """接受 ISO 字符串或毫秒时间戳，返回距今月数；失败返回 None"""
    try:
        if iso_or_ms is None:
            return None
        if isinstance(iso_or_ms, (int, float)) or str(iso_or_ms).isdigit():
            dt = datetime.fromtimestamp(int(iso_or_ms) / 1000, tz=timezone.utc)
        else:
            dt = datetime.fromisoformat(str(iso_or_ms).replace("Z", "+00:00"))
        return (datetime.now(timezone.utc) - dt).days / 30.44
    except Exception:
        return None


def human_num(n):
    if n is None:
        return "?"
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.1f}k"
    return str(n)


def check_npm(pkg):
    enc = urllib.parse.quote(pkg, safe="@/-._")
    data = fetch_json([f"{s}/{enc}" for s in NPM_SOURCES])
    if not data or "dist-tags" not in data:
        return None

    latest = data.get("dist-tags", {}).get("latest", "?")
    version_info = data.get("versions", {}).get(latest, {})
    times = data.get("time", {})
    published = times.get(latest)
    modified = times.get("modified")
    license_ = version_info.get("license") or data.get("license") or "?"
    if isinstance(license_, dict):
        license_ = license_.get("type", "?")
    deps = version_info.get("dependencies") or {}
    deprecated = version_info.get("deprecated") or data.get("deprecated")

    repo_url = ""
    r = version_info.get("repository") or data.get("repository")
    if isinstance(r, dict):
        repo_url = r.get("url", "")
    elif isinstance(r, str):
        repo_url = r

    # 下载量（scoped 包官方 API 不支持，跳过）
    weekly = None
    if not pkg.startswith("@"):
        d = fetch_json(f"https://api.npmjs.org/downloads/point/last-week/{enc}")
        if d and "downloads" in d:
            weekly = d["downloads"]

    gh = github_info(repo_url)
    months = months_since(published) or months_since(modified)
    return {
        "name": pkg,
        "version": latest,
        "months": months,
        "published": (published or "?")[:10],
        "weekly": weekly,
        "license": license_,
        "deps": len(deps),
        "deprecated": bool(deprecated),
        "archived": gh.get("archived") if gh else None,
        "pushed_months": gh.get("pushed_months") if gh else None,
        "stars": gh.get("stars") if gh else None,
        "open_issues": gh.get("open_issues") if gh else None,
        "repo": (gh.get("full_name") if gh else None) or (repo_url or "?"),
    }


def github_info(repo_url):
    if not repo_url:
        return None
    m = None
    for pat in (r"github\.com[:/]([^/]+)/([^/\s.]+)",):
        import re
        m = re.search(pat, repo_url)
        if m:
            break
    if not m:
        return None
    full = f"{m.group(1)}/{m.group(2)}"
    d = fetch_json(f"https://api.github.com/repos/{full}")
    if not d:
        return {"full_name": full}
    return {
        "full_name": full,
        "archived": bool(d.get("archived")),
        "stars": d.get("stargazers_count"),
        "open_issues": d.get("open_issues_count"),
        "pushed_months": months_since(d.get("pushed_at")),
    }


def check_maven(coord):
    """直查 Maven Central 的 maven-metadata.xml（比 solrsearch 稳定）。
    支持 g:a 坐标，或只给 artifact 时返回提示要求补全 group。
    """
    if ":" not in coord:
        print(f'UNKNOWN  | {coord} | Maven 查询请用 group:artifact 完整坐标，'
              f'例如 com.baomidou:mybatis-plus-core')
        return None
    g, a = coord.split(":", 1)
    rel = f"{g.replace('.', '/')}/{a}/maven-metadata.xml"
    xml = fetch_text([f"{s}/{rel}" for s in MAVEN_SOURCES])
    if not xml or "<metadata" not in xml:
        return None

    import re as _re

    def tag(name):
        m = _re.search(rf"<{name}>([^<]+)</{name}>", xml)
        return m.group(1).strip() if m else None

    latest = tag("latest") or tag("release") or tag("version")
    last_updated = tag("lastUpdated")  # 形如 20250115103000
    pub = "?"
    months = None
    if last_updated and len(last_updated) >= 8:
        try:
            dt = datetime.strptime(last_updated[:8], "%Y%m%d").replace(tzinfo=timezone.utc)
            pub = dt.strftime("%Y-%m-%d")
            months = (datetime.now(timezone.utc) - dt).days / 30.44
        except Exception:
            pass
    return {
        "name": coord,
        "version": latest or "?",
        "months": months,
        "published": pub,
        "weekly": None,
        "license": "需查 pom/LICENSE",
        "deps": "?",
        "deprecated": False,
        "archived": None,
        "pushed_months": None,
        "stars": None,
        "open_issues": None,
        "repo": f"repo1.maven.org/maven2/{g.replace('.', '/')}/{a}",
    }


def check_pypi(pkg):
    d = fetch_json(f"https://pypi.org/pypi/{urllib.parse.quote(pkg)}/json")
    if not d or "info" not in d:
        return None
    info = d["info"]
    uploads = d.get("urls", [])
    pub = None
    if uploads:
        pub = max((u.get("upload_time_iso_8601") or "" for u in uploads), default=None)
    license_ = info.get("license") or (info.get("license_expression") or "?")
    if isinstance(license_, str) and len(license_) > 28:
        license_ = license_[:28] + "…"
    return {
        "name": pkg,
        "version": info.get("version", "?"),
        "months": months_since(pub),
        "published": (pub or "?")[:10],
        "weekly": None,
        "license": license_,
        "deps": "?",
        "deprecated": False,
        "archived": None,
        "pushed_months": None,
        "stars": None,
        "open_issues": None,
        "repo": info.get("project_url") or info.get("home_page") or "?",
    }


def verdict(r):
    reasons = []
    level = "PASS"
    if r.get("deprecated") or r.get("archived"):
        level = "REJECT"
        reasons.append("已废弃/归档")
    m = r.get("months")
    if m is not None:
        if m > 24:
            level = "REJECT" if level != "REJECT" else level
            reasons.append(f"最后发版 {m:.0f} 个月前")
        elif m > 12:
            if level == "PASS":
                level = "WARN"
            reasons.append(f"近 {m:.0f} 个月未发版")
    pm = r.get("pushed_months")
    if pm is not None and pm > 18 and level == "PASS":
        level = "WARN"
        reasons.append(f"仓库 {pm:.0f} 个月无提交")
    if r.get("weekly") is not None and r["weekly"] < 1000:
        if level == "PASS":
            level = "WARN"
        reasons.append(f'周下载仅 {human_num(r["weekly"])}')
    lic = str(r.get("license", "")).upper()
    if any(x in lic for x in RISK_LICENSE):
        if level in ("PASS",):
            level = "LICENSE"
        reasons.append(f"License={r.get('license')} 商业闭源需确认")
    if level == "PASS" and not reasons:
        reasons.append("活跃度与授权正常")
    return level, "；".join(reasons)


def render(r, brief):
    level, reason = verdict(r)
    m = r.get("months")
    mstr = f'{m:.0f}月' if m is not None else "?"
    pmstr = f'{r["pushed_months"]:.0f}月' if r.get("pushed_months") is not None else "-"
    action = (
        f' → 行动: 不要推荐。用 WebSearch 搜 "{r["name"]} alternative" 找继任者，'
        f"并在回复中标明它已停止维护"
        if level == "REJECT"
        else ""
    )
    if brief:
        print(f'{level:8s} | {r["name"]} | {r["version"]} | {reason}{action}')
        return
    print(f"\n{'-' * 70}")
    print(f'{level:8s} {r["name"]}')
    print(f"  版本      : {r['version']}  (发布于 {r['published']}，距今 {mstr})")
    print(f"  仓库提交  : 距今 {pmstr}   归档: {r.get('archived')}   stars: {human_num(r.get('stars'))}")
    print(f"  周下载    : {human_num(r.get('weekly'))}")
    print(f"  License   : {r.get('license')}   直接依赖: {r.get('deps')}")
    print(f"  仓库      : {r.get('repo')}")
    print(f"  结论      : {reason}")
    if action:
        print(f"  建议动作  : {action.strip()}")


def main():
    ap = argparse.ArgumentParser(description="技术意图反译 - 候选技术核活")
    ap.add_argument("packages", nargs="+")
    ap.add_argument("--maven", action="store_true", help="按 Maven 坐标查询")
    ap.add_argument("--pypi", action="store_true", help="按 PyPI 包名查询")
    ap.add_argument("--brief", action="store_true", help="只输出结论行")
    args = ap.parse_args()

    any_ok = False
    for pkg in args.packages:
        if args.maven:
            r = check_maven(pkg)
        elif args.pypi:
            r = check_pypi(pkg)
        else:
            r = check_npm(pkg)
        if not r:
            print(f'{"UNKNOWN":8s} | {pkg} | 未能核实（网络受限或包不存在），不要凭记忆推荐')
            continue
        any_ok = True
        render(r, args.brief)

    if any_ok:
        print("\n判定说明: PASS=可推荐 / WARN=可推荐但需标注风险 / "
              "REJECT=不要推荐 / LICENSE=商业闭源需确认授权 / UNKNOWN=未核实")
    return 0


if __name__ == "__main__":
    sys.exit(main())
