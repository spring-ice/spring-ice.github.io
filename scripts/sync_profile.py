"""Generate springice.cc homepage (index.html) from GitHub profile data.

Homepage features baked into the template:
- Light/dark theme follows the system by default, manual toggle overrides.
- Chinese/English toggle, auto-detected from browser language.
- Blog entry link to blog.springice.cc.
All resources are local (avatar.webp) so everything loads via springice.cc.
"""
import html
import re
from collections import Counter
from datetime import date
import json
import os
import urllib.request
from pathlib import Path

USER = "spring-ice"
EXCLUDED = {"spring-ice", "spring-ice.github.io"}
INDEX = Path(__file__).resolve().parent.parent / "index.html"


def fetch_json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "springice-sync"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.load(resp)


def fetch_repos():
    try:
        repos = fetch_json(f"https://api.github.com/users/{USER}/repos?per_page=100&sort=updated&type=owner")
    except Exception as exc:
        print(f"repo fetch failed: {exc}")
        return []
    return [r for r in repos if not r.get("fork") and r.get("name") not in EXCLUDED]


def repo_items(repos):
    items = []
    for r in repos:
        name = html.escape(r.get("name") or "")
        desc = html.escape(r.get("description") or "")
        lang = html.escape(r.get("language") or "")
        url = html.escape(r.get("html_url") or "#", quote=True)
        lang_html = f'<span class="lang">{lang}</span>' if lang else ""
        items.append(f'<li><a href="{url}">{name}</a>{lang_html}<p>{desc}</p></li>')
    return "\n".join(items) or '<li><p data-zh="暂无仓库" data-en="No repositories yet">暂无仓库</p></li>'


def activity_items():
    try:
        events = fetch_json(f"https://api.github.com/users/{USER}/events/public?per_page=30")
    except Exception as exc:
        print(f"event fetch failed: {exc}")
        events = []
    items = []
    seen = set()
    for event in events if isinstance(events, list) else []:
        date = str(event.get("created_at", ""))[:10]
        full = (event.get("repo") or {}).get("name", "")
        if not date or not full:
            continue
        short = full.rsplit("/", 1)[-1]
        if short in EXCLUDED:
            continue
        url = f"https://github.com/{full}"
        payload = event.get("payload") or {}
        kind = event.get("type")
        if kind == "PushEvent":
            zh = f"{date} · 推送到 {short}"
            en = f"{date} · Pushed to {short}"
        elif kind == "CreateEvent" and payload.get("ref_type") == "repository":
            zh = f"{date} · 创建仓库 {short}"
            en = f"{date} · Created repository {short}"
        elif kind == "CreateEvent" and payload.get("ref_type") == "branch":
            zh = f"{date} · 在 {short} 创建分支 {payload.get('ref', '')}"
            en = f"{date} · Created branch {payload.get('ref', '')} in {short}"
        elif kind == "ReleaseEvent":
            release = payload.get("release") or {}
            tag = release.get("tag_name", "")
            zh = f"{date} · 发布 {short} {tag}".strip()
            en = f"{date} · Released {short} {tag}".strip()
            url = release.get("html_url") or url
        else:
            continue
        if zh in seen:
            continue
        seen.add(zh)
        items.append(
            f'<li><a href="{html.escape(url, quote=True)}" '
            f'data-zh="{html.escape(zh, quote=True)}" data-en="{html.escape(en, quote=True)}">'
            f"{html.escape(zh)}</a></li>"
        )
        if len(items) >= 5:
            break
    if not items:
        try:
            repos = fetch_json(f"https://api.github.com/users/{USER}/repos?per_page=100&sort=updated")
        except Exception:
            repos = []
        recent = sorted((r for r in repos if isinstance(r, dict) and r.get("pushed_at")), key=lambda r: r["pushed_at"], reverse=True) if isinstance(repos, list) else []
        for repo in recent[:8]:
            date = str(repo["pushed_at"])[:10]
            zh = f"{date} · 推送到 {repo.get('name', '')}"
            en = f"{date} · Pushed to {repo.get('name', '')}"
            items.append(
                f'<li><a href="{html.escape(repo.get("html_url") or "#", quote=True)}" '
                f'data-zh="{html.escape(zh, quote=True)}" data-en="{html.escape(en, quote=True)}">'
                f"{html.escape(zh)}</a></li>"
            )
    return "\n".join(items) or '<li><p data-zh="暂无最近动态" data-en="No recent activity">暂无最近动态</p></li>'



def fetch_contributions():
    """Parse the public contributions calendar; returns (total, grid_html)."""
    try:
        req = urllib.request.Request(
            f"https://github.com/users/{USER}/contributions",
            headers={"User-Agent": "Mozilla/5.0 springice-sync"},
        )
        page = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    except Exception as exc:
        print(f"contributions fetch failed: {exc}")
        return None, ""
    cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', page)
    counts = [int(n) for n in re.findall(r"(\d+) contributions? on", page)]
    total = sum(counts) if counts else None
    if not cells:
        return total, ""
    cells = sorted(cells)
    # Last 26 weeks, aligned to start on a Sunday.
    cells = cells[-26 * 7:]
    first = date.fromisoformat(cells[0][0])
    pad = (first.weekday() + 1) % 7  # Sunday=0
    blanks = '<i class="lvx"></i>' * pad
    grid = blanks + "".join(
        f'<i class="lv{level}" title="{day}"></i>' for day, level in cells
    )
    return total, grid


def fetch_stats(repos):
    stats = {"contrib": "—", "repos": str(len(repos)), "langs": "Python · HTML", "since": "2020"}
    try:
        user = fetch_json(f"https://api.github.com/users/{USER}")
        stats["repos"] = str(user.get("public_repos", len(repos)))
        stats["since"] = str(user.get("created_at", "2020"))[:4]
    except Exception as exc:
        print(f"user fetch failed: {exc}")
    langs = Counter(r.get("language") for r in repos if r.get("language"))
    if langs:
        stats["langs"] = " · ".join(name for name, _ in langs.most_common(2))
    total, grid = fetch_contributions()
    if total is not None:
        stats["contrib"] = str(total)
    stats["grid"] = grid
    return stats



CURATED = {
    "springice-blog": ("springice-blog · 春天的冰", "springice-blog · Ice in Spring",
        "自研引擎与 console 后台，GitHub 托管，发布约 20 秒上线，国内秒开",
        "Self-built engine and console on GitHub, live in about 20 seconds, fast in China"),
    "cf2dns-actions": ("cf2dns-actions", "cf2dns-actions",
        "Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析",
        "Auto-tests Cloudflare preferred IPs and syncs them to DNSPod carrier lines every 15 minutes"),
    "springice-images": ("图床 · img.springice.cc", "Image hosting · img.springice.cc",
        "独立图床仓库，长缓存 + 优选 IP 加速，博客图片国内秒开",
        "Separate image repo with long cache and preferred-IP acceleration"),
}
FALLBACK_FEATURED = ["springice-blog", "cf2dns-actions", "springice-images"]


def fetch_pinned():
    """Pinned repos via GraphQL (needs GITHUB_TOKEN); [] on any failure."""
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        return []
    query = {"query": "query{user(login:\"%s\"){pinnedItems(first:6,types:REPOSITORY){nodes{... on Repository{name description url stargazerCount primaryLanguage{name}}}}}}" % USER}
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps(query).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "springice-sync"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
        nodes = data["data"]["user"]["pinnedItems"]["nodes"]
        return [n for n in nodes if n and n.get("name") not in EXCLUDED]
    except Exception as exc:
        print(f"pinned fetch failed: {exc}")
        return []


def featured_cards():
    """Featured cards follow GitHub pinned repos; curated copy for known ones."""
    pinned = fetch_pinned()
    if pinned:
        entries = [(n["name"], n.get("description") or "", n.get("url") or f"https://github.com/{USER}/{n['name']}",
                    (n.get("primaryLanguage") or {}).get("name") or "", n.get("stargazerCount") or 0)
                   for n in pinned]
    else:
        entries = [(name, "", f"https://github.com/{USER}/{name}", "", 0) for name in FALLBACK_FEATURED]
    cards = []
    for name, desc, url, lang, stars in entries:
        zh_t, en_t, zh_d, en_d = CURATED.get(name, (name, name, desc, desc))
        meta = " · ".join(x for x in [lang, f"★ {stars}" if stars else ""] if x)
        meta_html = f'<span class="card-meta">{html.escape(meta)}</span>' if meta else ""
        cards.append(
            f'<a class="card" href="{html.escape(url, quote=True)}">'
            f'<h3 data-zh="{html.escape(zh_t, quote=True)}" data-en="{html.escape(en_t, quote=True)}">{html.escape(zh_t)}</h3>'
            f'<p data-zh="{html.escape(zh_d, quote=True)}" data-en="{html.escape(en_d, quote=True)}">{html.escape(zh_d)}</p>'
            f"{meta_html}</a>"
        )
    return "\n".join(cards), len(entries)



README_URL = f"https://raw.githubusercontent.com/{USER}/{USER}/main/README.md"
DEFAULT_PROFILE = {
    "tagline": "Building in Rust · Cloudflare · Open Source",
    "intro": "写小工具的人。把自己的服务全托管在 GitHub，零服务器，国内秒开。",
    "stack": "Rust · Cloudflare · Linux · Docker · Git · Python",
    "projects": [
        ("springice-blog", "https://github.com/spring-ice/springice-blog",
         "自研博客引擎与 console 后台，GitHub 托管，发布约 20 秒上线，国内秒开"),
        ("cf2dns-actions", "https://github.com/spring-ice/cf2dns-actions",
         "Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析"),
        ("springice-images", "https://github.com/spring-ice/springice-images",
         "独立图床仓库，长缓存 + 优选 IP 加速，博客图片国内秒开"),
    ],
}
EN_INTRO = "I build small tools and host all my services on GitHub — zero servers, fast in China."
EN_DESC = {
    "springice-blog": "Self-built blog engine and console on GitHub, live in about 20 seconds, fast in China",
    "cf2dns-actions": "Auto-tests Cloudflare preferred IPs and syncs them to DNSPod carrier lines every 15 minutes",
    "springice-images": "Separate image repo with long cache and preferred-IP acceleration",
}



STACK_COLORS={"Rust":"#dea584","Cloudflare":"#f38020","Linux":"#fcc624","Docker":"#2496ed","Git":"#f05032","Python":"#3776ab","JavaScript":"#f1e05a","TypeScript":"#3178c6","HTML":"#e34c26","CSS":"#563d7c","Go":"#00add8","Shell":"#89e051"}
def stack_badges(stack):
    items=[x.strip() for x in stack.split("·") if x.strip()]
    return "".join(f'<span class="badge"><i style="background:{STACK_COLORS.get(x,"#38bdf8")}"></i>{x}</span>' for x in items)

def fetch_profile():
    """Canonical homepage content lives in the profile README (spring-ice/spring-ice).

    GitHub profile and springice.cc are the same homepage; the two repos cannot
    merge, so this script renders the website from that one README.
    """
    profile = {k: (list(v) if isinstance(v, list) else v) for k, v in DEFAULT_PROFILE.items()}
    try:
        req = urllib.request.Request(README_URL, headers={"User-Agent": "springice-sync"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode("utf-8")
    except Exception as exc:
        print(f"profile README fetch failed, using defaults: {exc}")
        return profile
    lines = [ln.strip() for ln in text.splitlines()]
    plain = [ln for ln in lines if ln and not ln.startswith(("#", "|", "<", "[", "!"))]
    if plain:
        profile["tagline"] = plain[0]
    if len(plain) > 1:
        profile["intro"] = plain[1]
    stack_at = next((i for i, ln in enumerate(lines) if ln.startswith("## 技术栈")), None)
    if stack_at is not None:
        after = [ln for ln in lines[stack_at + 1:] if ln and not ln.startswith(("<!--", "!"))]
        if after:
            profile["stack"] = after[0]
    projects = []
    for ln in lines:
        m = re.match(r"\|\s*\[([^\]]+)\]\((https?://[^)]+)\)\s*\|\s*([^|]+)\|", ln)
        if m:
            projects.append((m.group(1).strip(), m.group(2).strip(), m.group(3).strip()))
    if projects:
        profile["projects"] = projects
    return profile


def profile_cards(profile):
    cards = []
    for name, url, desc in profile["projects"]:
        en = EN_DESC.get(name, desc)
        meta = ""
        try:
            r = fetch_json(f"https://api.github.com/repos/{USER}/{name}")
            meta = f'<p class="meta">★ {r["stargazers_count"]} · {html.escape(r["language"] or "-")} · {r["pushed_at"][:10]}</p>'
        except Exception as exc:
            print(f"repo meta failed {name}: {exc}")
        cards.append(
            f'<a class="card" href="{html.escape(url, quote=True)}">'
            f"<h3>{html.escape(name)}</h3>"
            f'<p data-zh="{html.escape(desc, quote=True)}" data-en="{html.escape(en, quote=True)}">{html.escape(desc)}</p>'
            f"{meta}</a>"
        )
    return "\n".join(cards)


TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>SpringIce</title>
<meta name="description" content="SpringIce · Building in Rust · Cloudflare · Open Source">
<link rel="canonical" href="https://springice.cc/">
<link rel="icon" href="/avatar.webp" type="image/webp">
<link rel="preload" as="image" href="/avatar.webp" fetchpriority="high">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f4f8fc">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#050a12">
<meta property="og:type" content="website">
<meta property="og:title" content="SpringIce">
<meta property="og:description" content="Building in Rust · Cloudflare · Open Source">
<meta property="og:url" content="https://springice.cc/">
<meta property="og:image" content="https://springice.cc/avatar.webp">
<meta name="twitter:card" content="summary">
<script>
(function(){try{var t=localStorage.getItem('springice-theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t;}catch(e){}})();
</script>
<style>
:root{--bg:#f4f8fc;--fg:#12222e;--muted:#5a7183;--card:rgba(255,255,255,.62);--border:rgba(18,60,90,.14);--soft:rgba(18,60,90,.1);--link:#0277bd;--accent:#0288d1;--accent2:#26c6da;--btn:rgba(255,255,255,.7);--c0:#dbe7ef;--c1:#9be9a8;--c2:#40c463;--c3:#30a14e;--c4:#216e39;--glow:rgba(38,198,218,.35)}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#050a12;--fg:#e8f2f8;--muted:#8fa8ba;--card:rgba(13,25,38,.55);--border:rgba(140,200,240,.16);--soft:rgba(140,200,240,.12);--link:#4fc3f7;--accent:#29b6f6;--accent2:#80deea;--btn:rgba(13,25,38,.7);--c0:#12222e;--c1:#0e4429;--c2:#006d32;--c3:#26a641;--c4:#39d353;--glow:rgba(41,182,246,.35)}}
:root[data-theme="dark"]{--bg:#050a12;--fg:#e8f2f8;--muted:#8fa8ba;--card:rgba(13,25,38,.55);--border:rgba(140,200,240,.16);--soft:rgba(140,200,240,.12);--link:#4fc3f7;--accent:#29b6f6;--accent2:#80deea;--btn:rgba(13,25,38,.7);--c0:#12222e;--c1:#0e4429;--c2:#006d32;--c3:#26a641;--c4:#39d353;--glow:rgba(41,182,246,.35)}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--fg);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.7;transition:background .3s ease,color .3s ease;overflow-x:hidden}
#stars{position:fixed;inset:0;z-index:0;pointer-events:none}
.halo{position:fixed;top:-220px;left:50%;transform:translateX(-50%);width:760px;height:460px;border-radius:50%;background:radial-gradient(closest-side,var(--glow),transparent);filter:blur(50px);z-index:0;pointer-events:none}
.wrap{position:relative;z-index:1;max-width:1100px;margin:0 auto;padding:22px clamp(16px,4vw,40px) calc(44px + env(safe-area-inset-bottom))}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap}
nav .brand{font-weight:700;color:var(--fg);letter-spacing:.02em}
nav .links{display:flex;align-items:center;gap:18px;flex-wrap:wrap;font-size:.95rem}
nav button{background:var(--btn);color:var(--fg);border:1px solid var(--border);border-radius:999px;padding:6px 14px;min-height:36px;font-size:.88rem;cursor:pointer;backdrop-filter:blur(8px);-webkit-tap-highlight-color:transparent}
nav button:hover{border-color:var(--accent)}
.hero{text-align:center;padding:clamp(44px,9vw,76px) 0 30px;animation:rise .8s ease both}
.avatar{width:clamp(92px,24vw,112px);height:clamp(92px,24vw,112px);border-radius:50%;border:2px solid var(--border);box-shadow:0 10px 40px var(--glow)}
h1{font-size:clamp(2.6rem,9vw,3.6rem);line-height:1.12;margin:22px 0 8px;letter-spacing:-.02em;background:linear-gradient(92deg,var(--fg) 30%,var(--accent) 70%,var(--accent2));-webkit-background-clip:text;background-clip:text;color:transparent}
.tagline{font-size:clamp(1.02rem,4.2vw,1.18rem);color:var(--muted);margin:0}
.intro{max-width:600px;margin:20px auto 0;color:var(--muted);text-wrap:balance}
.cta{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-top:28px}
.btn{border:1px solid var(--border);border-radius:999px;padding:10px 22px;min-height:44px;display:inline-flex;align-items:center;justify-content:center;background:var(--btn);color:var(--fg);font-weight:600;backdrop-filter:blur(8px);transition:transform .18s ease,border-color .18s ease}
.btn:hover{text-decoration:none;transform:translateY(-2px);border-color:var(--accent)}
.btn.primary{background:linear-gradient(92deg,var(--accent),var(--accent2));border-color:transparent;color:#fff}
.stats{display:grid;grid-template-columns:repeat(3,1fr);max-width:520px;margin:44px auto 8px;text-align:center}
.stat b{display:block;font-size:1.45rem;line-height:1.25}
.stat span{color:var(--muted);font-size:.85rem}
section{margin-top:clamp(38px,7vw,56px);animation:rise .8s ease both}
h2{font-size:1.25rem;margin:0 0 18px;display:flex;align-items:center;gap:12px}
h2::after{content:"";flex:1;height:1px;background:var(--soft)}
.badges{display:flex;flex-wrap:wrap;gap:8px}
.badge{border:1px solid var(--border);border-radius:999px;padding:2px 13px;font-size:.88rem;background:var(--card);backdrop-filter:blur(8px)}
.badge i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:14px}
.card{display:block;background:var(--card);border:1px solid var(--border);border-radius:16px;padding:18px 20px;color:var(--fg);backdrop-filter:blur(10px);transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease}
.card:hover{transform:translateY(-4px);border-color:var(--accent);box-shadow:0 14px 34px var(--glow);text-decoration:none}
.card h3{margin:0 0 6px;font-size:1.02rem}
.card .meta{color:var(--accent);font-size:.85rem;margin-top:10px}.card p{margin:0;color:var(--muted);font-size:.93rem}
.snake{width:100%;height:auto;display:block}.panel{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:18px 20px;backdrop-filter:blur(10px)}
.contrib{padding-bottom:4px}
.grid{display:grid;grid-template-rows:repeat(7,1fr);grid-auto-flow:column;grid-auto-columns:1fr;gap:2px;width:100%;margin:0 auto}
.grid i{aspect-ratio:1;border-radius:2px;background:var(--c0)}
.grid i.lv1{background:var(--c1)}.grid i.lv2{background:var(--c2)}.grid i.lv3{background:var(--c3)}.grid i.lv4{background:var(--c4)}
.grid i.lvx{background:transparent}
.legend{display:flex;align-items:center;gap:4px;color:var(--muted);font-size:.82rem;margin-top:10px;justify-content:flex-end}
.legend i{width:10px;height:10px;border-radius:2px;display:inline-block}
.stack{color:var(--muted);margin:0}
ul.repos{list-style:none;padding:0;margin:0}
ul.repos li{padding:11px 2px;border-bottom:1px solid var(--soft)}
ul.repos li:last-child{border-bottom:none}
ul.repos p{margin:2px 0 0;color:var(--muted);font-size:.93rem}
.lang{margin-left:10px;font-size:.8rem;color:var(--accent);border:1px solid var(--border);border-radius:999px;padding:1px 9px}
footer{text-align:center;color:var(--muted);margin-top:56px;font-size:.93rem}
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
@media(max-width:640px){
nav .links{gap:14px}
.cta{flex-direction:column;align-items:stretch;max-width:320px;margin-left:auto;margin-right:auto}
.badges{justify-content:center!important}
.card{padding:16px 18px}
.snake{width:100%;height:auto;display:block}.panel{padding:16px 14px}
.stat b{font-size:1.3rem}
}
@media(min-width:641px) and (max-width:860px){.cards{grid-template-columns:1fr 1fr}}

.layout{display:grid;grid-template-columns:296px minmax(0,1fr);gap:clamp(24px,4vw,48px);align-items:start;margin-top:clamp(20px,4vw,40px)}
.sidebar{position:sticky;top:24px}
.sidebar .avatar{width:min(296px,100%);height:auto;aspect-ratio:1;border-radius:50%}
.sidebar h1{font-size:clamp(1.6rem,3vw,2rem);margin:16px 0 2px}
.username{color:var(--muted);font-size:1.05rem;margin:0 0 14px}
.bio{margin:0 0 16px}
.side-links{list-style:none;padding:0;margin:16px 0 0;color:var(--muted);font-size:.95rem}
.side-links li{margin:6px 0;overflow-wrap:anywhere}
.follow-line{margin-top:14px;color:var(--muted);font-size:.95rem}
.follow-line b{color:var(--fg)}
.main{min-width:0}
.readme-card{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:clamp(20px,3.5vw,36px);backdrop-filter:blur(10px)}
.readme-card .tagline{font-size:clamp(1.05rem,2.4vw,1.3rem);color:var(--fg);font-weight:600}
.readme-card .intro{margin:14px 0 0;max-width:none}
@media(max-width:1023px){
.layout{grid-template-columns:1fr}
.sidebar{position:static;display:grid;grid-template-columns:auto 1fr;column-gap:20px;align-items:center}
.sidebar .avatar{width:112px}
.sidebar .side-main{min-width:0}
.sidebar h1{margin-top:0}
}
@media(max-width:767px){
.cards{grid-template-columns:1fr}
.cta{flex-direction:column;align-items:stretch}
}
@media(min-width:768px){.cards{grid-template-columns:1fr 1fr}}
@media(min-width:1024px){.cards{grid-template-columns:repeat(3,1fr)}}
@media(min-width:1440px){.wrap{max-width:1200px}}
@media(max-width:479px){
.sidebar{grid-template-columns:auto 1fr;column-gap:14px}
.sidebar .avatar{width:84px}
.username{margin-bottom:8px}
.bio{font-size:.95rem}
}
@media(prefers-reduced-motion:reduce){.hero,section{animation:none}}
:focus-visible{outline:2px solid var(--accent);outline-offset:3px;border-radius:6px}
::selection{background:var(--glow)}
</style>
</head>
<body>
<canvas id="stars" aria-hidden="true"></canvas>
<div class="halo" aria-hidden="true"></div>
<div class="wrap">
<nav>
<span class="brand">SpringIce</span>
<span class="links">
<button id="lang-toggle" type="button" aria-label="Switch language">EN</button>
<button id="theme-toggle" type="button" aria-label="Switch theme">◐</button>
</span>
</nav>
<header class="hero">
<img class="avatar" src="/avatar.webp" width="112" height="112" alt="SpringIce" fetchpriority="high" decoding="async">
<h1>SpringIce</h1>
<p class="tagline">__TAGLINE__</p>
<p class="intro" data-zh="__INTRO_ZH__" data-en="__INTRO_EN__">__INTRO_ZH__</p>
<div class="cta">
<a class="btn primary" href="https://blog.springice.cc" data-zh="读博客" data-en="Read the blog">读博客</a>
<a class="btn" href="https://github.com/spring-ice" data-zh="在 GitHub 关注" data-en="Follow on GitHub">在 GitHub 关注</a>
</div>
</header>
<section>
<h2 data-zh="精选项目" data-en="Featured">精选项目</h2>
<div class="cards">
__FEATURED_CARDS__
</div>
</section>
<section>
<h2 data-zh="技术栈" data-en="Stack">技术栈</h2>
<div class="badges">__STACK_BADGES__</div>
</section>
<section>
<h2 data-zh="贡献图 · 最近半年" data-en="Contributions · last 6 months">贡献图 · 最近半年</h2>
<div class="panel snake-panel">
<picture>
<source media="(prefers-color-scheme: dark)" srcset="/snake-dark.svg">
<img class="snake" src="/snake.svg" alt="contribution snake" loading="lazy" decoding="async">
</picture>
</div>
</section>
<footer>© 2026 SpringIce · springice.cc</footer>
</div>
<script>
(function(){
var langBtn=document.getElementById('lang-toggle');
function setLang(l){
document.documentElement.lang=(l==='en')?'en':'zh-CN';
document.querySelectorAll('[data-zh]').forEach(function(el){el.textContent=(l==='en')?el.dataset.en:el.dataset.zh;});
document.title='SpringIce';
langBtn.textContent=(l==='en')?'中文':'EN';
document.title=(l==='en')?'SpringIce':'SpringIce';if(window.__langManual){try{localStorage.setItem('springice-lang',l);}catch(e){}}
}
var saved=null;try{saved=localStorage.getItem('springice-lang');}catch(e){}
setLang(saved||((navigator.language||'').toLowerCase().indexOf('zh')===0?'zh':'en'));
langBtn.addEventListener('click',function(){window.__langManual=true;setLang(document.documentElement.lang==='en'?'zh':'en');});
var themeBtn=document.getElementById('theme-toggle');
var order=['auto','light','dark'];var icons={auto:'◐',light:'☀',dark:'☾'};
function currentTheme(){var t=null;try{t=localStorage.getItem('springice-theme');}catch(e){}return (t==='light'||t==='dark')?t:'auto';}
function applyTheme(t){
if(t==='auto'){document.documentElement.removeAttribute('data-theme');try{localStorage.removeItem('springice-theme');}catch(e){}}
else{document.documentElement.dataset.theme=t;try{localStorage.setItem('springice-theme',t);}catch(e){}}
themeBtn.textContent=icons[t];themeBtn.title=t;
}
applyTheme(currentTheme());
themeBtn.addEventListener('click',function(){var i=order.indexOf(currentTheme());applyTheme(order[(i+1)%order.length]);});
/* Starfield / ice-crystal particles, Astro Sphere inspired */
var canvas=document.getElementById('stars'),ctx=canvas.getContext('2d');
var reduced=window.matchMedia('(prefers-reduced-motion: reduce)').matches;
var stars=[],W=0,H=0,raf=null;
function isDark(){var t=document.documentElement.dataset.theme;if(t)return t==='dark';return window.matchMedia('(prefers-color-scheme: dark)').matches;}
function resize(){
W=canvas.width=window.innerWidth;H=canvas.height=window.innerHeight;
var n=Math.min(160,Math.floor(W*H/11000));stars=[];
for(var i=0;i<n;i++)stars.push({x:Math.random()*W,y:Math.random()*H,r:Math.random()*1.4+.3,p:Math.random()*Math.PI*2,s:.4+Math.random()*.9,v:.02+Math.random()*.08});
}
function draw(t){
ctx.clearRect(0,0,W,H);
var dark=isDark();
for(var i=0;i<stars.length;i++){var st=stars[i];
var a=.25+.55*Math.abs(Math.sin(t*.0006*st.s+st.p));
ctx.beginPath();ctx.arc(st.x,st.y,st.r,0,Math.PI*2);
ctx.fillStyle=dark?('rgba(180,225,255,'+a+')'):('rgba(2,119,189,'+(a*.55)+')');
ctx.fill();
if(!reduced){st.y+=st.v;if(st.y>H+2){st.y=-2;st.x=Math.random()*W;}}
}
if(!reduced&&!document.hidden)raf=requestAnimationFrame(draw);
}
resize();draw(0);
window.addEventListener('resize',function(){resize();if(reduced)draw(0);});
document.addEventListener('visibilitychange',function(){if(!document.hidden&&!reduced){cancelAnimationFrame(raf);raf=requestAnimationFrame(draw);}});
new MutationObserver(function(){if(reduced)draw(0);}).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
})();
</script>
</body>
</html>
"""



def sync_snake():
    for name in ("github-contribution-grid-snake.svg","github-contribution-grid-snake-dark.svg"):
        try:
            req=urllib.request.Request(f"https://raw.githubusercontent.com/{USER}/{USER}/output/{name}",headers={"User-Agent":"spring-ice-sync"})
            data=urllib.request.urlopen(req,timeout=30).read()
            (INDEX.parent/name.replace("github-contribution-grid-","")).write_bytes(data)
        except Exception as e:
            print("snake fetch failed:",e)

def sync_avatar():
    try:
        import io
        from PIL import Image
        req = urllib.request.Request("https://github.com/spring-ice.png?size=240", headers={"User-Agent": "spring-ice-sync"})
        data = urllib.request.urlopen(req, timeout=30).read()
        img = Image.open(io.BytesIO(data)).convert("RGBA").resize((240, 240))
        img.save(INDEX.parent / "avatar.webp", "WEBP", quality=85)
        print("updated avatar.webp")
    except Exception as e:
        print(f"avatar sync failed, keeping existing avatar.webp: {e}")


def main():
    repos = fetch_repos()
    stats = fetch_stats(repos)
    profile = fetch_profile()
    try:
        account = fetch_json(f"https://api.github.com/users/{USER}")
    except Exception:
        account = {}
    html_text = (
        TEMPLATE.replace("__FEATURED_CARDS__", profile_cards(profile))
        .replace("__TAGLINE__", html.escape(profile["tagline"]))
        .replace("__INTRO_ZH__", html.escape(profile["intro"], quote=True))
        .replace("__INTRO_EN__", html.escape(EN_INTRO, quote=True))
        .replace("__STACK_BADGES__", stack_badges(profile["stack"]))
        .replace("__BIO__", html.escape(account.get("bio") or profile["tagline"]))
        .replace("__FOLLOWERS__", str(account.get("followers", 0)))
        .replace("__FOLLOWING__", str(account.get("following", 0)))
        .replace("__REPO_ITEMS__", repo_items(repos))
        .replace("__ACTIVITY_ITEMS__", activity_items())
        .replace("__CONTRIB_TOTAL__", stats["contrib"])
        .replace("__REPO_COUNT__", stats["repos"])
        .replace("__TOP_LANGS__", stats["langs"])
        .replace("__SINCE_YEAR__", stats["since"])
        .replace("__CONTRIB_GRID__", stats["grid"])
    )
    INDEX.write_text(html_text, encoding="utf-8")
    print(f"wrote {INDEX} with {len(repos)} repos")
    sync_avatar()
    sync_snake()


if __name__ == "__main__":
    main()
