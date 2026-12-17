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
        if len(items) >= 6:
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


TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="color-scheme" content="light dark">
<title>SpringIce · 春天的冰</title>
<meta name="description" content="SpringIce · 春天的冰 · Building in Rust · Cloudflare · Open Source">
<script>
(function(){try{var t=localStorage.getItem('springice-theme');if(t==='light'||t==='dark')document.documentElement.dataset.theme=t;}catch(e){}})();
</script>
<style>
:root{--bg:#f6f8fa;--fg:#1f2328;--muted:#59636e;--card:#ffffff;--border:#d1d9e0;--soft:#e8edf1;--link:#0969da;--lang:#0550ae;--btn:#f6f8fa;--green:#1f883d;--c0:#ebedf0;--c1:#9be9a8;--c2:#40c463;--c3:#30a14e;--c4:#216e39}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0d1117;--fg:#e6edf3;--muted:#8b949e;--card:#161b22;--border:#30363d;--soft:#21262d;--link:#58a6ff;--lang:#79c0ff;--btn:#21262d;--green:#238636;--c0:#161b22;--c1:#0e4429;--c2:#006d32;--c3:#26a641;--c4:#39d353}}
:root[data-theme="dark"]{--bg:#0d1117;--fg:#e6edf3;--muted:#8b949e;--card:#161b22;--border:#30363d;--soft:#21262d;--link:#58a6ff;--lang:#79c0ff;--btn:#21262d;--green:#238636;--c0:#161b22;--c1:#0e4429;--c2:#006d32;--c3:#26a641;--c4:#39d353}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.65;transition:background .25s ease,color .25s ease}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
.wrap{max-width:1080px;margin:0 auto;padding:20px 20px 40px}
nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;padding-bottom:16px;border-bottom:1px solid var(--soft);margin-bottom:28px}
nav .brand{font-weight:700;color:var(--fg)}
nav .links{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
nav button{background:var(--btn);color:var(--fg);border:1px solid var(--border);border-radius:999px;padding:3px 12px;font-size:.88rem;cursor:pointer}
nav button:hover{border-color:var(--link)}
.layout{display:grid;grid-template-columns:280px 1fr;gap:36px;align-items:start}
aside .avatar{width:100%;max-width:260px;aspect-ratio:1;border-radius:50%;border:2px solid var(--border);display:block}
aside h1{font-size:1.7rem;margin:16px 0 0;line-height:1.25}
aside .username{color:var(--muted);font-size:1.15rem;margin:0 0 12px}
aside .bio{margin:0 0 16px}
.btn{display:block;text-align:center;border:1px solid var(--border);border-radius:8px;padding:6px 12px;margin-bottom:10px;background:var(--btn);color:var(--fg);font-weight:600}
.btn:hover{text-decoration:none;border-color:var(--muted)}
.btn.primary{background:var(--green);border-color:var(--green);color:#fff}
.meta{list-style:none;padding:0;margin:16px 0 0;color:var(--muted);font-size:.93rem}
.meta li{margin:6px 0}
.panel{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:20px 22px;margin-bottom:20px;transition:background .25s ease}
.panel h2{font-size:1.05rem;margin:0 0 12px}
.panel p{margin:8px 0}
.badges{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.badge{border:1px solid var(--border);border-radius:999px;padding:2px 12px;font-size:.88rem;color:var(--fg)}
.badge i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:7px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));gap:14px;margin-bottom:20px}
.stat{background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px;text-align:center}
.stat b{display:block;font-size:1.7rem;line-height:1.2}
.stat span{color:var(--muted);font-size:.88rem}
.contrib{overflow-x:auto;padding-bottom:4px}
.grid{display:grid;grid-template-rows:repeat(7,10px);grid-auto-flow:column;grid-auto-columns:10px;gap:2px;width:max-content}
.grid i{width:10px;height:10px;border-radius:2px;background:var(--c0)}
.grid i.lv1{background:var(--c1)}.grid i.lv2{background:var(--c2)}.grid i.lv3{background:var(--c3)}.grid i.lv4{background:var(--c4)}
.grid i.lvx{background:transparent}
.legend{display:flex;align-items:center;gap:4px;color:var(--muted);font-size:.82rem;margin-top:10px}
.legend i{width:10px;height:10px;border-radius:2px;display:inline-block}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:14px}
.card{display:block;background:var(--card);border:1px solid var(--border);border-radius:12px;padding:16px 18px;color:var(--fg);transition:transform .18s ease,border-color .18s ease}
.card:hover{transform:translateY(-3px);border-color:var(--link);text-decoration:none}
.card h3{margin:0 0 6px;font-size:1rem;color:var(--link)}
.card p{margin:0;color:var(--muted);font-size:.92rem}
ul.repos{list-style:none;padding:0;margin:0}ul.repos li{padding:12px 2px;border-bottom:1px solid var(--soft)}
ul.repos li:last-child{border-bottom:none}
ul.repos p{margin:2px 0 0;color:var(--muted);font-size:.93rem}
.lang{margin-left:10px;font-size:.8rem;color:var(--lang);border:1px solid var(--border);border-radius:999px;padding:1px 9px}
footer{text-align:center;color:var(--muted);margin-top:36px;font-size:.93rem}
@media(max-width:820px){.layout{grid-template-columns:1fr;gap:24px}aside{text-align:left}aside .avatar{max-width:150px}}
</style>
</head>
<body>
<div class="wrap">
<nav>
<span class="brand">SpringIce</span>
<span class="links">
<a href="https://blog.springice.cc" data-zh="博客" data-en="Blog">博客</a>
<a href="https://github.com/spring-ice">GitHub</a>
<button id="lang-toggle" type="button" aria-label="Switch language">EN</button>
<button id="theme-toggle" type="button" aria-label="Switch theme">◐</button>
</span>
</nav>
<div class="layout">
<aside>
<img class="avatar" src="/avatar.webp" width="260" height="260" alt="SpringIce">
<h1>SpringIce</h1>
<p class="username">spring-ice · <span data-zh="春天的冰" data-en="Ice in Spring">春天的冰</span></p>
<p class="bio">Building in Rust · Cloudflare · Open Source</p>
<a class="btn primary" href="https://github.com/spring-ice" data-zh="在 GitHub 关注" data-en="Follow on GitHub">在 GitHub 关注</a>
<a class="btn" href="https://blog.springice.cc" data-zh="读博客" data-en="Read the blog">读博客</a>
<ul class="meta">
<li><a href="https://springice.cc">springice.cc</a></li>
<li><a href="https://blog.springice.cc">blog.springice.cc</a></li>
<li><span data-zh="加入 GitHub 于" data-en="Joined GitHub in">加入 GitHub 于</span> __SINCE_YEAR__</li>
</ul>
</aside>
<main>
<section class="panel">
<h2>README</h2>
<p data-zh="写小工具的人。最近在用 Rust 和 Cloudflare，把自己的服务全部搬到 GitHub 上托管：博客、图床、主页、优选 IP 脚本，零服务器。" data-en="I build small tools. Lately with Rust and Cloudflare, moving all my own services onto GitHub hosting: blog, image hosting, homepage and preferred-IP scripts, zero servers.">写小工具的人。最近在用 Rust 和 Cloudflare，把自己的服务全部搬到 GitHub 上托管：博客、图床、主页、优选 IP 脚本，零服务器。</p>
<div class="badges">
<span class="badge"><i style="background:#dea584"></i>Rust</span>
<span class="badge"><i style="background:#f38020"></i>Cloudflare</span>
<span class="badge"><i style="background:#fcc624"></i>Linux</span>
<span class="badge"><i style="background:#2496ed"></i>Docker</span>
<span class="badge"><i style="background:#f05032"></i>Git</span>
<span class="badge"><i style="background:#3572A5"></i>Python</span>
</div>
</section>
<section class="stats">
<div class="stat"><b>__CONTRIB_TOTAL__</b><span data-zh="近一年贡献" data-en="Contributions (1y)">近一年贡献</span></div>
<div class="stat"><b>__REPO_COUNT__</b><span data-zh="公开仓库" data-en="Public repos">公开仓库</span></div>
<div class="stat"><b>__TOP_LANGS__</b><span data-zh="主要语言" data-en="Top languages">主要语言</span></div>
<div class="stat"><b>__SINCE_YEAR__</b><span data-zh="加入 GitHub" data-en="On GitHub since">加入 GitHub</span></div>
</section>
<section class="panel">
<h2 data-zh="贡献图 · 最近半年" data-en="Contributions · last 6 months">贡献图 · 最近半年</h2>
<div class="contrib"><div class="grid">__CONTRIB_GRID__</div></div>
<div class="legend"><span data-zh="少" data-en="Less">少</span><i style="background:var(--c0)"></i><i style="background:var(--c1)"></i><i style="background:var(--c2)"></i><i style="background:var(--c3)"></i><i style="background:var(--c4)"></i><span data-zh="多" data-en="More">多</span></div>
</section>
<section class="panel">
<h2 data-zh="精选项目" data-en="Pinned">精选项目</h2>
<div class="cards">
<a class="card" href="https://blog.springice.cc"><h3 data-zh="春天的冰 · 博客" data-en="Ice in Spring · Blog">春天的冰 · 博客</h3><p data-zh="自研博客与图床，GitHub 托管，优选 IP 加速，国内秒开" data-en="Self-built blog and image hosting on GitHub, accelerated for fast access in China">自研博客与图床，GitHub 托管，优选 IP 加速，国内秒开</p></a>
<a class="card" href="https://github.com/spring-ice/cf2dns-actions"><h3>cf2dns-actions</h3><p data-zh="Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析" data-en="Picks the fastest Cloudflare IPs and syncs them to DNSPod carrier lines every 15 minutes">Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析</p></a>
<a class="card" href="https://springice.cc"><h3>springice.cc</h3><p data-zh="个人主页，GitHub Pages 托管 + Cloudflare for SaaS + 优选 IP 加速，内容与 GitHub 主页自动同步" data-en="This homepage: GitHub Pages + Cloudflare for SaaS + preferred-IP acceleration, auto-synced with my GitHub profile">个人主页，GitHub Pages 托管 + Cloudflare for SaaS + 优选 IP 加速，内容与 GitHub 主页自动同步</p></a>
<div class="card"><h3 data-zh="Cloudflare 工具集" data-en="Cloudflare Tools">Cloudflare 工具集</h3><p data-zh="订阅转换、占位页、边缘工具，跑在 Workers 免费档上" data-en="Subscription converter, placeholder pages and edge tools on the Workers free tier">订阅转换、占位页、边缘工具，跑在 Workers 免费档上</p></div>
</div>
</section>
<section class="panel">
<h2 data-zh="最近动态" data-en="Recent Activity">最近动态</h2>
<ul class="repos">
__ACTIVITY_ITEMS__
</ul>
</section>
<section class="panel">
<h2 data-zh="全部仓库" data-en="Repositories">全部仓库</h2>
<ul class="repos">
__REPO_ITEMS__
</ul>
</section>
</main>
</div>
<footer><strong>SpringIce</strong> · <a href="https://blog.springice.cc" data-zh="博客" data-en="Blog">博客</a> · <a href="https://github.com/spring-ice">GitHub</a> · <a href="https://springice.cc">springice.cc</a></footer>
</div>
<script>
(function(){
var langBtn=document.getElementById('lang-toggle');
function setLang(l){
document.documentElement.lang=(l==='en')?'en':'zh-CN';
document.querySelectorAll('[data-zh]').forEach(function(el){el.textContent=(l==='en')?el.dataset.en:el.dataset.zh;});
document.title=(l==='en')?'SpringIce · Ice in Spring':'SpringIce · 春天的冰';
langBtn.textContent=(l==='en')?'中文':'EN';
try{localStorage.setItem('springice-lang',l);}catch(e){}
}
var saved=null;try{saved=localStorage.getItem('springice-lang');}catch(e){}
var initial=saved||((navigator.language||'').toLowerCase().indexOf('zh')===0?'zh':'en');
setLang(initial);
langBtn.addEventListener('click',function(){setLang(document.documentElement.lang==='en'?'zh':'en');});
var themeBtn=document.getElementById('theme-toggle');
var order=['auto','light','dark'];var icons={auto:'◐',light:'☀',dark:'☾'};
function currentTheme(){var t=null;try{t=localStorage.getItem('springice-theme');}catch(e){}return (t==='light'||t==='dark')?t:'auto';}
function applyTheme(t){
if(t==='auto'){document.documentElement.removeAttribute('data-theme');try{localStorage.removeItem('springice-theme');}catch(e){}}
else{document.documentElement.dataset.theme=t;try{localStorage.setItem('springice-theme',t);}catch(e){}}
themeBtn.textContent=icons[t];
themeBtn.title=t;
}
applyTheme(currentTheme());
themeBtn.addEventListener('click',function(){var i=order.indexOf(currentTheme());applyTheme(order[(i+1)%order.length]);});
})();
</script>
</body>
</html>
"""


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
    html_text = (
        TEMPLATE.replace("__REPO_ITEMS__", repo_items(repos))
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


if __name__ == "__main__":
    main()
