"""Generate springice.cc homepage (index.html) from GitHub profile data."""
import html
import json
import os
import urllib.request
from pathlib import Path

USER = "spring-ice"
EXCLUDED = {"spring-ice", "spring-ice.github.io"}
INDEX = Path(__file__).resolve().parent.parent / "index.html"


def fetch_repos():
    url = f"https://api.github.com/users/{USER}/repos?per_page=100&sort=updated&type=owner"
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "springice-sync"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            repos = json.load(resp)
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
    return "\n".join(items) or '<li><p>暂无仓库</p></li>'


TEMPLATE = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SpringIce · 春天的冰</title>
<meta name="description" content="SpringIce · 春天的冰 · Building in Rust · Cloudflare · Open Source">
<style>
*{box-sizing:border-box}body{margin:0;background:#0d1117;color:#e6edf3;font-family:-apple-system,BlinkMacSystemFont,"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;line-height:1.7}
main{max-width:860px;margin:0 auto;padding:56px 20px 40px}
header{text-align:center;margin-bottom:40px}
.avatar{width:120px;height:120px;border-radius:50%;border:2px solid #30363d}
h1{font-size:2.6rem;margin:16px 0 4px}.tagline{color:#8b949e;margin:0}
h2{font-size:1.35rem;margin:40px 0 14px;border-bottom:1px solid #21262d;padding-bottom:8px}
a{color:#58a6ff;text-decoration:none}a:hover{text-decoration:underline}
.stack{color:#c9d1d9}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:16px}
.card{display:block;background:#161b22;border:1px solid #30363d;border-radius:14px;padding:20px;color:#e6edf3;transition:transform .18s ease,border-color .18s ease}
.card:hover{transform:translateY(-4px);border-color:#58a6ff;text-decoration:none}
.card h3{margin:0 0 8px;font-size:1.1rem}.card p{margin:0;color:#8b949e;font-size:.95rem}
ul.repos{list-style:none;padding:0;margin:0}ul.repos li{padding:14px 4px;border-bottom:1px solid #21262d}
ul.repos p{margin:4px 0 0;color:#8b949e}.lang{margin-left:10px;font-size:.8rem;color:#79c0ff;border:1px solid #30363d;border-radius:999px;padding:1px 9px}
footer{text-align:center;color:#8b949e;margin-top:48px;font-size:.95rem}
@media(max-width:560px){main{padding:36px 16px 32px}h1{font-size:2.1rem}}
</style>
</head>
<body>
<main>
<header>
<img class="avatar" src="https://github.com/spring-ice.png" width="120" height="120" alt="SpringIce">
<h1>SpringIce</h1>
<p class="tagline"><strong>春天的冰</strong><br>
Building in Rust · Cloudflare · Open Source</p>
</header>
<section>
<h2>关于我</h2>
<p>我做小而锋利的工具：Rust 程序、Cloudflare Workers 和自托管服务，追求快、隐私、自己掌控。I build small, sharp tools — Rust programs, Cloudflare Workers, and self-hosted services that stay fast, private, and under my own control.</p>
<p>🦀 Rust：性能关键的小工具 · ☁️ Cloudflare：Workers / DNS / 边缘路由 / 优选 IP · 🐧 Linux：服务器、Docker、自动化 · 🔒 隐私优先：无追踪、无噪音</p>
</section>
<section>
<h2>技术栈</h2>
<p class="stack">Rust · Cloudflare · Linux · Docker · Git</p>
</section>
<section>
<h2>精选项目</h2>
<div class="cards">
<a class="card" href="https://github.com/spring-ice/cf2dns-actions"><h3>cf2dns-actions</h3><p>Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析</p></a>
<a class="card" href="https://springice.cc"><h3>springice.cc</h3><p>个人主页，GitHub Pages 托管 + Cloudflare for SaaS + 优选 IP 加速，内容与 GitHub 主页自动同步</p></a>
<div class="card"><h3>Cloudflare 工具集</h3><p>订阅转换、占位页、边缘工具，跑在 Workers 免费档上</p></div>
</div>
</section>
<section>
<h2>全部仓库</h2>
<ul class="repos">
__REPO_ITEMS__
</ul>
</section>
<footer><strong>SpringIce</strong> · <a href="https://github.com/spring-ice">GitHub</a> · <a href="https://springice.cc">springice.cc</a></footer>
</main>
</body>
</html>
"""


def main():
    repos = fetch_repos()
    INDEX.write_text(TEMPLATE.replace("__REPO_ITEMS__", repo_items(repos)), encoding="utf-8")
    print(f"wrote {INDEX} with {len(repos)} repos")


if __name__ == "__main__":
    main()
