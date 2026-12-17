"""Generate springice.cc homepage (index.html) from GitHub profile data.

Homepage features baked into the template:
- Light/dark theme follows the system by default, manual toggle overrides.
- Chinese/English toggle, auto-detected from browser language.
- Blog entry link to blog.springice.cc.
All resources are local (avatar.webp) so everything loads via springice.cc.
"""
import html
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
            count = payload.get("size", len(payload.get("commits") or []))
            zh = f"{date} · 推送到 {short}（{count} 个 commit）"
            en = f"{date} · Pushed to {short} ({count} commits)"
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
        items.append(
            f'<li><a href="{html.escape(url, quote=True)}" '
            f'data-zh="{html.escape(zh, quote=True)}" data-en="{html.escape(en, quote=True)}">'
            f"{html.escape(zh)}</a></li>"
        )
        if len(items) >= 8:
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
:root{--bg:#f6f8fa;--fg:#1f2328;--muted:#59636e;--card:#ffffff;--border:#d1d9e0;--soft:#e8edf1;--link:#0969da;--lang:#0550ae}
@media(prefers-color-scheme:dark){:root:not([data-theme="light"]){--bg:#0d1117;--fg:#e6edf3;--muted:#8b949e;--card:#161b22;--border:#30363d;--soft:#21262d;--link:#58a6ff;--lang:#79c0ff}}
:root[data-theme="dark"]{--bg:#0d1117;--fg:#e6edf3;--muted:#8b949e;--card:#161b22;--border:#30363d;--soft:#21262d;--link:#58a6ff;--lang:#79c0ff}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.7;transition:background .25s ease,color .25s ease}
main{max-width:860px;margin:0 auto;padding:24px 20px 40px}
nav{display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:36px}
nav .brand{font-weight:700;color:var(--fg)}
nav .links{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
nav button{background:var(--card);color:var(--fg);border:1px solid var(--border);border-radius:999px;padding:3px 12px;font-size:.88rem;cursor:pointer}
nav button:hover{border-color:var(--link)}
header{text-align:center;margin-bottom:40px}
.avatar{width:120px;height:120px;border-radius:50%;border:2px solid var(--border)}
h1{font-size:2.6rem;margin:16px 0 4px}.tagline{color:var(--muted);margin:0}
h2{font-size:1.35rem;margin:40px 0 14px;border-bottom:1px solid var(--soft);padding-bottom:8px}
a{color:var(--link);text-decoration:none}a:hover{text-decoration:underline}
.stack{color:var(--fg)}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px}
.card{display:block;background:var(--card);border:1px solid var(--border);border-radius:14px;padding:20px;color:var(--fg);transition:transform .18s ease,border-color .18s ease,background .25s ease}
.card:hover{transform:translateY(-4px);border-color:var(--link);text-decoration:none}
.card h3{margin:0 0 8px;font-size:1.1rem}.card p{margin:0;color:var(--muted);font-size:.95rem}
ul.repos{list-style:none;padding:0;margin:0}ul.repos li{padding:14px 4px;border-bottom:1px solid var(--soft)}
ul.repos p{margin:4px 0 0;color:var(--muted)}.lang{margin-left:10px;font-size:.8rem;color:var(--lang);border:1px solid var(--border);border-radius:999px;padding:1px 9px}
footer{text-align:center;color:var(--muted);margin-top:48px;font-size:.95rem}
@media(max-width:560px){main{padding:18px 16px 32px}h1{font-size:2.1rem}}
</style>
</head>
<body>
<main>
<nav>
<span class="brand">SpringIce</span>
<span class="links">
<a href="https://blog.springice.cc" data-zh="博客" data-en="Blog">博客</a>
<a href="https://github.com/spring-ice">GitHub</a>
<button id="lang-toggle" type="button" aria-label="Switch language">EN</button>
<button id="theme-toggle" type="button" aria-label="Switch theme">◐</button>
</span>
</nav>
<header>
<img class="avatar" src="/avatar.webp" width="120" height="120" alt="SpringIce">
<h1>SpringIce</h1>
<p class="tagline"><strong data-zh="春天的冰" data-en="Ice in Spring">春天的冰</strong><br>
Building in Rust · Cloudflare · Open Source</p>
</header>
<section>
<h2 data-zh="关于我" data-en="About">关于我</h2>
<p data-zh="写小工具的人。最近在用 Rust 和 Cloudflare，把自己的服务全部搬到 GitHub 上托管。" data-en="I build small tools. Lately with Rust and Cloudflare, moving all my own services onto GitHub hosting.">写小工具的人。最近在用 Rust 和 Cloudflare，把自己的服务全部搬到 GitHub 上托管。</p>
<p data-zh="Rust 小工具 · Cloudflare Workers 与 DNS · Linux、Docker、自动化" data-en="Rust tools · Cloudflare Workers &amp; DNS · Linux, Docker, automation">Rust 小工具 · Cloudflare Workers 与 DNS · Linux、Docker、自动化</p>
</section>
<section>
<h2 data-zh="技术栈" data-en="Stack">技术栈</h2>
<p class="stack">Rust · Cloudflare · Linux · Docker · Git</p>
</section>
<section>
<h2 data-zh="精选项目" data-en="Featured">精选项目</h2>
<div class="cards">
<a class="card" href="https://blog.springice.cc"><h3 data-zh="春天的冰 · 博客" data-en="Ice in Spring · Blog">春天的冰 · 博客</h3><p data-zh="自研博客与图床，GitHub 托管，优选 IP 加速，国内秒开" data-en="Self-built blog and image hosting on GitHub, accelerated for fast access in China">自研博客与图床，GitHub 托管，优选 IP 加速，国内秒开</p></a>
<a class="card" href="https://github.com/spring-ice/cf2dns-actions"><h3>cf2dns-actions</h3><p data-zh="Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析" data-en="Picks the fastest Cloudflare IPs and syncs them to DNSPod carrier lines every 15 minutes">Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析</p></a>
<a class="card" href="https://springice.cc"><h3>springice.cc</h3><p data-zh="个人主页，GitHub Pages 托管 + Cloudflare for SaaS + 优选 IP 加速，内容与 GitHub 主页自动同步" data-en="This homepage: GitHub Pages + Cloudflare for SaaS + preferred-IP acceleration, auto-synced with my GitHub profile">个人主页，GitHub Pages 托管 + Cloudflare for SaaS + 优选 IP 加速，内容与 GitHub 主页自动同步</p></a>
<div class="card"><h3 data-zh="Cloudflare 工具集" data-en="Cloudflare Tools">Cloudflare 工具集</h3><p data-zh="订阅转换、占位页、边缘工具，跑在 Workers 免费档上" data-en="Subscription converter, placeholder pages and edge tools on the Workers free tier">订阅转换、占位页、边缘工具，跑在 Workers 免费档上</p></div>
</div>
</section>
<section>
<h2 data-zh="最近动态" data-en="Recent Activity">最近动态</h2>
<ul class="repos">
__ACTIVITY_ITEMS__
</ul>
</section>
<section>
<h2 data-zh="全部仓库" data-en="Repositories">全部仓库</h2>
<ul class="repos">
__REPO_ITEMS__
</ul>
</section>
<footer><strong>SpringIce</strong> · <a href="https://blog.springice.cc" data-zh="博客" data-en="Blog">博客</a> · <a href="https://github.com/spring-ice">GitHub</a> · <a href="https://springice.cc">springice.cc</a></footer>
</main>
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
    html_text = TEMPLATE.replace("__REPO_ITEMS__", repo_items(repos)).replace("__ACTIVITY_ITEMS__", activity_items())
    INDEX.write_text(html_text, encoding="utf-8")
    print(f"wrote {INDEX} with {len(repos)} repos")
    sync_avatar()


if __name__ == "__main__":
    main()
