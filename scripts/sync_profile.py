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
         "博客引擎与 console 后台，GitHub 托管，发布约 20 秒上线，国内秒开"),
        ("cf2dns-actions", "https://github.com/spring-ice/cf2dns-actions",
         "Cloudflare 优选 IP 自动测速，每 15 分钟同步到 DNSPod 移动/联通/电信三线解析"),
        ("springice-images", "https://github.com/spring-ice/springice-images",
         "独立图床仓库，长缓存 + 优选 IP 加速，博客图片国内秒开"),
    ],
}
EN_INTRO = "I build open-source tools and host everything on GitHub — zero servers, fast in China."
EN_DESC = {
    "springice-blog": "Zero-server, zero-cost blog system, fast in China. Rust engine and console, hosted on GitHub",
    "cf2dns-actions": "Auto-updates Cloudflare preferred IPs to DNSPod every 15 minutes, per carrier line",
    "springice-images": "Image hosting repo for SpringIce Blog, organized by year/month, long-cache CDN",
}



STACK_COLORS={"Rust":"#dea584","Cloudflare":"#f38020","Linux":"#fcc624","Docker":"#2496ed","Git":"#f05032","Python":"#3776ab","JavaScript":"#f1e05a","TypeScript":"#3178c6","HTML":"#e34c26","CSS":"#563d7c","Go":"#00add8","Shell":"#89e051"}

STACK_ICONS={'Rust': 'M23.8346 11.7033l-1.0073-.6236a13.7268 13.7268 0 00-.0283-.2936l.8656-.8069a.3483.3483 0 00-.1154-.578l-1.1066-.414a8.4958 8.4958 0 00-.087-.2856l.6904-.9587a.3462.3462 0 00-.2257-.5446l-1.1663-.1894a9.3574 9.3574 0 00-.1407-.2622l.49-1.0761a.3437.3437 0 00-.0274-.3361.3486.3486 0 00-.3006-.154l-1.1845.0416a6.7444 6.7444 0 00-.1873-.2268l.2723-1.153a.3472.3472 0 00-.417-.4172l-1.1532.2724a14.0183 14.0183 0 00-.2278-.1873l.0415-1.1845a.3442.3442 0 00-.49-.328l-1.076.491c-.0872-.0476-.1742-.0952-.2623-.1407l-.1903-1.1673A.3483.3483 0 0016.256.955l-.9597.6905a8.4867 8.4867 0 00-.2855-.086l-.414-1.1066a.3483.3483 0 00-.5781-.1154l-.8069.8666a9.2936 9.2936 0 00-.2936-.0284L12.2946.1683a.3462.3462 0 00-.5892 0l-.6236 1.0073a13.7383 13.7383 0 00-.2936.0284L9.9803.3374a.3462.3462 0 00-.578.1154l-.4141 1.1065c-.0962.0274-.1903.0567-.2855.086L7.744.955a.3483.3483 0 00-.5447.2258L7.009 2.348a9.3574 9.3574 0 00-.2622.1407l-1.0762-.491a.3462.3462 0 00-.49.328l.0416 1.1845a7.9826 7.9826 0 00-.2278.1873L3.8413 3.425a.3472.3472 0 00-.4171.4171l.2713 1.1531c-.0628.075-.1255.1509-.1863.2268l-1.1845-.0415a.3462.3462 0 00-.328.49l.491 1.0761a9.167 9.167 0 00-.1407.2622l-1.1662.1894a.3483.3483 0 00-.2258.5446l.6904.9587a13.303 13.303 0 00-.087.2855l-1.1065.414a.3483.3483 0 00-.1155.5781l.8656.807a9.2936 9.2936 0 00-.0283.2935l-1.0073.6236a.3442.3442 0 000 .5892l1.0073.6236c.008.0982.0182.1964.0283.2936l-.8656.8079a.3462.3462 0 00.1155.578l1.1065.4141c.0273.0962.0567.1914.087.2855l-.6904.9587a.3452.3452 0 00.2268.5447l1.1662.1893c.0456.088.0922.1751.1408.2622l-.491 1.0762a.3462.3462 0 00.328.49l1.1834-.0415c.0618.0769.1235.1528.1873.2277l-.2713 1.1541a.3462.3462 0 00.4171.4161l1.153-.2713c.075.0638.151.1255.2279.1863l-.0415 1.1845a.3442.3442 0 00.49.327l1.0761-.49c.087.0486.1741.0951.2622.1407l.1903 1.1662a.3483.3483 0 00.5447.2268l.9587-.6904a9.299 9.299 0 00.2855.087l.414 1.1066a.3452.3452 0 00.5781.1154l.8079-.8656c.0972.0111.1954.0203.2936.0294l.6236 1.0073a.3472.3472 0 00.5892 0l.6236-1.0073c.0982-.0091.1964-.0183.2936-.0294l.8069.8656a.3483.3483 0 00.578-.1154l.4141-1.1066a8.4626 8.4626 0 00.2855-.087l.9587.6904a.3452.3452 0 00.5447-.2268l.1903-1.1662c.088-.0456.1751-.0931.2622-.1407l1.0762.49a.3472.3472 0 00.49-.327l-.0415-1.1845a6.7267 6.7267 0 00.2267-.1863l1.1531.2713a.3472.3472 0 00.4171-.416l-.2713-1.1542c.0628-.0749.1255-.1508.1863-.2278l1.1845.0415a.3442.3442 0 00.328-.49l-.49-1.076c.0475-.0872.0951-.1742.1407-.2623l1.1662-.1893a.3483.3483 0 00.2258-.5447l-.6904-.9587.087-.2855 1.1066-.414a.3462.3462 0 00.1154-.5781l-.8656-.8079c.0101-.0972.0202-.1954.0283-.2936l1.0073-.6236a.3442.3442 0 000-.5892zm-6.7413 8.3551a.7138.7138 0 01.2986-1.396.714.714 0 11-.2997 1.396zm-.3422-2.3142a.649.649 0 00-.7715.5l-.3573 1.6685c-1.1035.501-2.3285.7795-3.6193.7795a8.7368 8.7368 0 01-3.6951-.814l-.3574-1.6684a.648.648 0 00-.7714-.499l-1.473.3158a8.7216 8.7216 0 01-.7613-.898h7.1676c.081 0 .1356-.0141.1356-.088v-2.536c0-.074-.0536-.0881-.1356-.0881h-2.0966v-1.6077h2.2677c.2065 0 1.1065.0587 1.394 1.2088.0901.3533.2875 1.5044.4232 1.8729.1346.413.6833 1.2381 1.2685 1.2381h3.5716a.7492.7492 0 00.1296-.0131 8.7874 8.7874 0 01-.8119.9526zM6.8369 20.024a.714.714 0 11-.2997-1.396.714.714 0 01.2997 1.396zM4.1177 8.9972a.7137.7137 0 11-1.304.5791.7137.7137 0 011.304-.579zm-.8352 1.9813l1.5347-.6824a.65.65 0 00.33-.8585l-.3158-.7147h1.2432v5.6025H3.5669a8.7753 8.7753 0 01-.2834-3.348zm6.7343-.5437V8.7836h2.9601c.153 0 1.0792.1772 1.0792.8697 0 .575-.7107.7815-1.2948.7815zm10.7574 1.4862c0 .2187-.008.4363-.0243.651h-.9c-.09 0-.1265.0586-.1265.1477v.413c0 .973-.5487 1.1846-1.0296 1.2382-.4576.0517-.9648-.1913-1.0275-.4717-.2704-1.5186-.7198-1.8436-1.4305-2.4034.8817-.5599 1.799-1.386 1.799-2.4915 0-1.1936-.819-1.9458-1.3769-2.3153-.7825-.5163-1.6491-.6195-1.883-.6195H5.4682a8.7651 8.7651 0 014.907-2.7699l1.0974 1.151a.648.648 0 00.9182.0213l1.227-1.1743a8.7753 8.7753 0 016.0044 4.2762l-.8403 1.8982a.652.652 0 00.33.8585l1.6178.7188c.0283.2875.0425.577.0425.8717zm-9.3006-9.5993a.7128.7128 0 11.984 1.0316.7137.7137 0 01-.984-1.0316zm8.3389 6.71a.7107.7107 0 01.9395-.3625.7137.7137 0 11-.9405.3635z', 'Python': 'M11.858 0c-.978.005-1.913.088-2.736.234C6.7.662 6.26 1.558 6.26 3.21v2.182h5.725v.727H4.111c-1.664 0-3.121 1-3.577 2.903-.526 2.181-.549 3.542 0 5.82.407 1.694 1.379 2.902 3.043 2.902h1.969v-2.616c0-1.89 1.635-3.557 3.576-3.557h5.72c1.591 0 2.862-1.31 2.862-2.91v-5.45c0-1.553-1.309-2.718-2.863-2.977A18 18 0 0 0 11.858 0M8.762 1.755c.591 0 1.074.491 1.074 1.095 0 .601-.483 1.087-1.074 1.087A1.08 1.08 0 0 1 7.688 2.85c0-.604.48-1.095 1.074-1.095m9.656 4.364v2.543c0 1.971-1.671 3.63-3.577 3.63H9.122c-1.566 0-2.862 1.34-2.862 2.91v5.452c0 1.551 1.349 2.464 2.862 2.91 1.813.532 3.55.628 5.72 0 1.44-.418 2.862-1.258 2.862-2.91V18.47h-5.719v-.727h8.582c1.664 0 2.284-1.16 2.862-2.903.598-1.793.573-3.518 0-5.819-.41-1.656-1.196-2.903-2.862-2.903zm-3.216 13.807a1.08 1.08 0 0 1 1.074 1.088c0 .604-.48 1.094-1.074 1.094-.592 0-1.075-.49-1.075-1.094 0-.601.483-1.088 1.075-1.088', 'JavaScript': 'M0 0h24v24H0V0zm22.034 18.276c-.175-1.095-.888-2.015-3.003-2.873-.736-.345-1.554-.585-1.797-1.14-.091-.33-.105-.51-.046-.705.15-.646.915-.84 1.515-.66.39.12.75.42.976.9 1.034-.676 1.034-.676 1.755-1.125-.27-.42-.404-.601-.586-.78-.63-.705-1.469-1.065-2.834-1.034l-.705.089c-.676.165-1.32.525-1.71 1.005-1.14 1.291-.811 3.541.569 4.471 1.365 1.02 3.361 1.244 3.616 2.205.24 1.17-.87 1.545-1.966 1.41-.811-.18-1.26-.586-1.755-1.336l-1.83 1.051c.21.48.45.689.81 1.109 1.74 1.756 6.09 1.666 6.871-1.004.029-.09.24-.705.074-1.65l.046.067zm-8.983-7.245h-2.248c0 1.938-.009 3.864-.009 5.805 0 1.232.063 2.363-.138 2.711-.33.689-1.18.601-1.566.48-.396-.196-.597-.466-.83-.855-.063-.105-.11-.196-.127-.196l-1.825 1.125c.305.63.75 1.172 1.324 1.517.855.51 2.004.675 3.207.405.783-.226 1.458-.691 1.811-1.411.51-.93.402-2.07.397-3.346.012-2.054 0-4.109 0-6.179l.004-.056z', 'HTML': 'M1.5 0h21l-1.91 21.563L11.977 24l-8.564-2.438L1.5 0zm7.031 9.75l-.232-2.718 10.059.003.23-2.622L5.412 4.41l.698 8.01h9.126l-.326 3.426-2.91.804-2.955-.81-.188-2.11H6.248l.33 4.171L12 19.351l5.379-1.443.744-8.157H8.531z', 'Cloudflare': 'M16.5088 16.8447c.1475-.5068.0908-.9707-.1553-1.3154-.2246-.3164-.6045-.499-1.0615-.5205l-8.6592-.1123a.1559.1559 0 0 1-.1333-.0713c-.0283-.042-.0351-.0986-.021-.1553.0278-.084.1123-.1484.2036-.1562l8.7359-.1123c1.0351-.0489 2.1601-.8868 2.5537-1.9136l.499-1.3013c.0215-.0561.0293-.1128.0147-.168-.5625-2.5463-2.835-4.4453-5.5499-4.4453-2.5039 0-4.6284 1.6177-5.3876 3.8614-.4927-.3658-1.1187-.5625-1.794-.499-1.2026.119-2.1665 1.083-2.2861 2.2856-.0283.31-.0069.6128.0635.894C1.5683 13.171 0 14.7754 0 16.752c0 .1748.0142.3515.0352.5273.0141.083.0844.1475.1689.1475h15.9814c.0909 0 .1758-.0645.2032-.1553l.12-.4268zm2.7568-5.5634c-.0771 0-.1611 0-.2383.0112-.0566 0-.1054.0415-.127.0976l-.3378 1.1744c-.1475.5068-.0918.9707.1543 1.3164.2256.3164.6055.498 1.0625.5195l1.8437.1133c.0557 0 .1055.0263.1329.0703.0283.043.0351.1074.0214.1562-.0283.084-.1132.1485-.204.1553l-1.921.1123c-1.041.0488-2.1582.8867-2.5527 1.914l-.1406.3585c-.0283.0713.0215.1416.0986.1416h6.5977c.0771 0 .1474-.0489.169-.126.1122-.4082.1757-.837.1757-1.2803 0-2.6025-2.125-4.727-4.7344-4.727', 'Linux': 'M12.504 0c-.155 0-.315.008-.48.021-4.226.333-3.105 4.807-3.17 6.298-.076 1.092-.3 1.953-1.05 3.02-.885 1.051-2.127 2.75-2.716 4.521-.278.832-.41 1.684-.287 2.489a.424.424 0 00-.11.135c-.26.268-.45.6-.663.839-.199.199-.485.267-.797.4-.313.136-.658.269-.864.68-.09.189-.136.394-.132.602 0 .199.027.4.055.536.058.399.116.728.04.97-.249.68-.28 1.145-.106 1.484.174.334.535.47.94.601.81.2 1.91.135 2.774.6.926.466 1.866.67 2.616.47.526-.116.97-.464 1.208-.946.587-.003 1.23-.269 2.26-.334.699-.058 1.574.267 2.577.2.025.134.063.198.114.333l.003.003c.391.778 1.113 1.132 1.884 1.071.771-.06 1.592-.536 2.257-1.306.631-.765 1.683-1.084 2.378-1.503.348-.199.629-.469.649-.853.023-.4-.2-.811-.714-1.376v-.097l-.003-.003c-.17-.2-.25-.535-.338-.926-.085-.401-.182-.786-.492-1.046h-.003c-.059-.054-.123-.067-.188-.135a.357.357 0 00-.19-.064c.431-1.278.264-2.55-.173-3.694-.533-1.41-1.465-2.638-2.175-3.483-.796-1.005-1.576-1.957-1.56-3.368.026-2.152.236-6.133-3.544-6.139zm.529 3.405h.013c.213 0 .396.062.584.198.19.135.33.332.438.533.105.259.158.459.166.724 0-.02.006-.04.006-.06v.105a.086.086 0 01-.004-.021l-.004-.024a1.807 1.807 0 01-.15.706.953.953 0 01-.213.335.71.71 0 00-.088-.042c-.104-.045-.198-.064-.284-.133a1.312 1.312 0 00-.22-.066c.05-.06.146-.133.183-.198.053-.128.082-.264.088-.402v-.02a1.21 1.21 0 00-.061-.4c-.045-.134-.101-.2-.183-.333-.084-.066-.167-.132-.267-.132h-.016c-.093 0-.176.03-.262.132a.8.8 0 00-.205.334 1.18 1.18 0 00-.09.4v.019c.002.089.008.179.02.267-.193-.067-.438-.135-.607-.202a1.635 1.635 0 01-.018-.2v-.02a1.772 1.772 0 01.15-.768c.082-.22.232-.406.43-.533a.985.985 0 01.594-.2zm-2.962.059h.036c.142 0 .27.048.399.135.146.129.264.288.344.465.09.199.14.4.153.667v.004c.007.134.006.2-.002.266v.08c-.03.007-.056.018-.083.024-.152.055-.274.135-.393.2.012-.09.013-.18.003-.267v-.015c-.012-.133-.04-.2-.082-.333a.613.613 0 00-.166-.267.248.248 0 00-.183-.064h-.021c-.071.006-.13.04-.186.132a.552.552 0 00-.12.27.944.944 0 00-.023.33v.015c.012.135.037.2.08.334.046.134.098.2.166.268.01.009.02.018.034.024-.07.057-.117.07-.176.136a.304.304 0 01-.131.068 2.62 2.62 0 01-.275-.402 1.772 1.772 0 01-.155-.667 1.759 1.759 0 01.08-.668 1.43 1.43 0 01.283-.535c.128-.133.26-.2.418-.2zm1.37 1.706c.332 0 .733.065 1.216.399.293.2.523.269 1.052.468h.003c.255.136.405.266.478.399v-.131a.571.571 0 01.016.47c-.123.31-.516.643-1.063.842v.002c-.268.135-.501.333-.775.465-.276.135-.588.292-1.012.267a1.139 1.139 0 01-.448-.067 3.566 3.566 0 01-.322-.198c-.195-.135-.363-.332-.612-.465v-.005h-.005c-.4-.246-.616-.512-.686-.71-.07-.268-.005-.47.193-.6.224-.135.38-.271.483-.336.104-.074.143-.102.176-.131h.002v-.003c.169-.202.436-.47.839-.601.139-.036.294-.065.466-.065zm2.8 2.142c.358 1.417 1.196 3.475 1.735 4.473.286.534.855 1.659 1.102 3.024.156-.005.33.018.513.064.646-1.671-.546-3.467-1.089-3.966-.22-.2-.232-.335-.123-.335.59.534 1.365 1.572 1.646 2.757.13.535.16 1.104.021 1.67.067.028.135.06.205.067 1.032.534 1.413.938 1.23 1.537v-.043c-.06-.003-.12 0-.18 0h-.016c.151-.467-.182-.825-1.065-1.224-.915-.4-1.646-.336-1.77.465-.008.043-.013.066-.018.135-.068.023-.139.053-.209.064-.43.268-.662.669-.793 1.187-.13.533-.17 1.156-.205 1.869v.003c-.02.334-.17.838-.319 1.35-1.5 1.072-3.58 1.538-5.348.334a2.645 2.645 0 00-.402-.533 1.45 1.45 0 00-.275-.333c.182 0 .338-.03.465-.067a.615.615 0 00.314-.334c.108-.267 0-.697-.345-1.163-.345-.467-.931-.995-1.788-1.521-.63-.4-.986-.87-1.15-1.396-.165-.534-.143-1.085-.015-1.645.245-1.07.873-2.11 1.274-2.763.107-.065.037.135-.408.974-.396.751-1.14 2.497-.122 3.854a8.123 8.123 0 01.647-2.876c.564-1.278 1.743-3.504 1.836-5.268.048.036.217.135.289.202.218.133.38.333.59.465.21.201.477.335.876.335.039.003.075.006.11.006.412 0 .73-.134.997-.268.29-.134.52-.334.74-.4h.005c.467-.135.835-.402 1.044-.7zm2.185 8.958c.037.6.343 1.245.882 1.377.588.134 1.434-.333 1.791-.765l.211-.01c.315-.007.577.01.847.268l.003.003c.208.199.305.53.391.876.085.4.154.78.409 1.066.486.527.645.906.636 1.14l.003-.007v.018l-.003-.012c-.015.262-.185.396-.498.595-.63.401-1.746.712-2.457 1.57-.618.737-1.37 1.14-2.036 1.191-.664.053-1.237-.2-1.574-.898l-.005-.003c-.21-.4-.12-1.025.056-1.69.176-.668.428-1.344.463-1.897.037-.714.076-1.335.195-1.814.12-.465.308-.797.641-.984l.045-.022zm-10.814.049h.01c.053 0 .105.005.157.014.376.055.706.333 1.023.752l.91 1.664.003.003c.243.533.754 1.064 1.189 1.637.434.598.77 1.131.729 1.57v.006c-.057.744-.48 1.148-1.125 1.294-.645.135-1.52.002-2.395-.464-.968-.536-2.118-.469-2.857-.602-.369-.066-.61-.2-.723-.4-.11-.2-.113-.602.123-1.23v-.004l.002-.003c.117-.334.03-.752-.027-1.118-.055-.401-.083-.71.043-.94.16-.334.396-.4.69-.533.294-.135.64-.202.915-.47h.002v-.002c.256-.268.445-.601.668-.838.19-.201.38-.336.663-.336zm7.159-9.074c-.435.201-.945.535-1.488.535-.542 0-.97-.267-1.28-.466-.154-.134-.28-.268-.373-.335-.164-.134-.144-.333-.074-.333.109.016.129.134.199.2.096.066.215.2.36.333.292.2.68.467 1.167.467.485 0 1.053-.267 1.398-.466.195-.135.445-.334.648-.467.156-.136.149-.267.279-.267.128.016.034.134-.147.332a8.097 8.097 0 01-.69.468zm-1.082-1.583V5.64c-.006-.02.013-.042.029-.05.074-.043.18-.027.26.004.063 0 .16.067.15.135-.006.049-.085.066-.135.066-.055 0-.092-.043-.141-.068-.052-.018-.146-.008-.163-.065zm-.551 0c-.02.058-.113.049-.166.066-.047.025-.086.068-.14.068-.05 0-.13-.02-.136-.068-.01-.066.088-.133.15-.133.08-.031.184-.047.259-.005.019.009.036.03.03.05v.02h.003z', 'Docker': 'M13.983 11.078h2.119a.186.186 0 00.186-.185V9.006a.186.186 0 00-.186-.186h-2.119a.185.185 0 00-.185.185v1.888c0 .102.083.185.185.185m-2.954-5.43h2.118a.186.186 0 00.186-.186V3.574a.186.186 0 00-.186-.185h-2.118a.185.185 0 00-.185.185v1.888c0 .102.082.185.185.185m0 2.716h2.118a.187.187 0 00.186-.186V6.29a.186.186 0 00-.186-.185h-2.118a.185.185 0 00-.185.185v1.887c0 .102.082.185.185.186m-2.93 0h2.12a.186.186 0 00.184-.186V6.29a.185.185 0 00-.185-.185H8.1a.185.185 0 00-.185.185v1.887c0 .102.083.185.185.186m-2.964 0h2.119a.186.186 0 00.185-.186V6.29a.185.185 0 00-.185-.185H5.136a.186.186 0 00-.186.185v1.887c0 .102.084.185.186.186m5.893 2.715h2.118a.186.186 0 00.186-.185V9.006a.186.186 0 00-.186-.186h-2.118a.185.185 0 00-.185.185v1.888c0 .102.082.185.185.185m-2.93 0h2.12a.185.185 0 00.184-.185V9.006a.185.185 0 00-.184-.186h-2.12a.185.185 0 00-.184.185v1.888c0 .102.083.185.185.185m-2.964 0h2.119a.185.185 0 00.185-.185V9.006a.185.185 0 00-.184-.186h-2.12a.186.186 0 00-.186.186v1.887c0 .102.084.185.186.185m-2.92 0h2.12a.185.185 0 00.184-.185V9.006a.185.185 0 00-.184-.186h-2.12a.185.185 0 00-.184.185v1.888c0 .102.082.185.185.185M23.763 9.89c-.065-.051-.672-.51-1.954-.51-.338.001-.676.03-1.01.087-.248-1.7-1.653-2.53-1.716-2.566l-.344-.199-.226.327c-.284.438-.49.922-.612 1.43-.23.97-.09 1.882.403 2.661-.595.332-1.55.413-1.744.42H.751a.751.751 0 00-.75.748 11.376 11.376 0 00.692 4.062c.545 1.428 1.355 2.48 2.41 3.124 1.18.723 3.1 1.137 5.275 1.137.983.003 1.963-.086 2.93-.266a12.248 12.248 0 003.823-1.389c.98-.567 1.86-1.288 2.61-2.136 1.252-1.418 1.998-2.997 2.553-4.4h.221c1.372 0 2.215-.549 2.68-1.009.309-.293.55-.65.707-1.046l.098-.288Z', 'Git': 'M13.09 23.549a1.54 1.54 0 0 1-2.18 0L.451 13.089a1.54 1.54 0 0 1 0-2.179l7.191-7.19 2.733 2.733a1.85 1.85 0 0 0 .964 2.326v6.66a1.849 1.849 0 1 0 1.54 0V8.957l2.508 2.508a1.85 1.85 0 1 0 1.09-1.09l-2.634-2.634a1.85 1.85 0 0 0-2.378-2.377L8.73 2.63 10.91.451a1.54 1.54 0 0 1 2.179 0l10.459 10.46a1.54 1.54 0 0 1 0 2.179z'}
def stack_badges(stack):
    items=[x.strip() for x in stack.split("·") if x.strip()]
    out=[]
    for x in items:
        icon=f'<svg viewBox="0 0 24 24" width="13" height="13" fill="{STACK_COLORS.get(x,"#38bdf8")}" aria-hidden="true"><path d="{STACK_ICONS[x]}"/></svg>' if x in STACK_ICONS else f'<i style="background:{STACK_COLORS.get(x,"#38bdf8")}"></i>'
        out.append(f'<span class="badge">{icon}{x}</span>')
    return "".join(out)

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
        names = re.findall(r"!\[([^\]]+)\]\(https://img\.shields\.io", "\n".join(lines[stack_at + 1:]))
        if names:
            profile["stack"] = " · ".join(names)
    projects = []
    for ln in lines:
        m = re.match(r"\|\s*\[([^\]]+)\]\((https?://[^)]+)\)\s*\|\s*([^|]+)\|", ln)
        if m:
            projects.append((re.sub(r"<[^>]+>", "", m.group(1)).strip(), m.group(2).strip(), m.group(3).strip()))
    if projects:
        profile["projects"] = [
            (name, url, fetch_repo_intro(name) or desc)
            for name, url, desc in projects
        ]
    return profile


def fetch_repo_intro(name):
    """Project intro comes from the repo itself: first paragraph of its README."""
    try:
        req = urllib.request.Request(
            f"https://raw.githubusercontent.com/{USER}/{name}/main/README.md",
            headers={"User-Agent": "springice-sync"})
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode("utf-8")
    except Exception as exc:
        print(f"repo intro fetch failed for {name}: {exc}")
        return None
    for ln in text.splitlines():
        ln = ln.strip()
        if not ln or ln.startswith(("#", "|", "<", "[", "!", "-", ">")):
            continue
        if "简体中文" in ln and "English" in ln:
            continue
        desc = re.sub(r"\*\*([^*]+)\*\*", r"\1", ln)
        desc = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", desc)
        desc = desc.replace("`", "").replace("自研", "").replace("与后台", "与 console 后台")
        desc = re.split(r"[；;]", desc)[0].strip()
        if len(desc) > 64:
            parts = re.split(r"(?<=[。])", desc)
            desc = parts[0].strip()
        if len(desc) > 64:
            cut = max(desc.rfind("：", 0, 64), desc.rfind("，", 0, 64), desc.rfind("、", 0, 64), desc.rfind(". ", 0, 64))
            desc = desc[:cut].rstrip("，、. ") if cut > 20 else desc[:64].rstrip() + "…"
        return desc.rstrip("。")
    return None


def profile_cards(profile):
    cards = []
    for name, url, desc in profile["projects"]:
        en = EN_DESC.get(name, desc)
        meta = ""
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
<meta name="description" content="SpringIce（春天的冰）：做开源小工具的人。博客引擎、图床与 Cloudflare 优选 IP 加速，全部托管在 GitHub，零服务器，国内秒开。">
<meta name="keywords" content="SpringIce,春天的冰,开源,博客引擎,Cloudflare,优选IP,GitHub Pages,Rust">
<meta name="author" content="SpringIce">
<meta name="robots" content="index,follow">
<link rel="canonical" href="https://springice.cc/">
<link rel="icon" href="/avatar.webp" type="image/webp">
<link rel="preload" as="image" href="/avatar.webp" fetchpriority="high">
<meta name="theme-color" media="(prefers-color-scheme: light)" content="#f4f8fc">
<meta name="theme-color" media="(prefers-color-scheme: dark)" content="#050a12">
<meta property="og:type" content="website">
<meta property="og:title" content="SpringIce">
<meta property="og:description" content="Building in Rust · Cloudflare · Open Source">
<meta property="og:url" content="https://springice.cc/">
<meta property="og:image" content="https://springice.cc/og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="zh_CN">
<meta name="twitter:card" content="summary_large_image">
<script type="application/ld+json">{"@context":"https://schema.org","@type":"Person","name":"SpringIce","url":"https://springice.cc/","sameAs":["https://github.com/spring-ice","https://blog.springice.cc/"],"knowsAbout":["Rust","Cloudflare","Open Source"]}</script>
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
.hero{text-align:center;padding:clamp(30px,7vw,64px) 0 22px;animation:rise .8s ease both}
.avatar{width:clamp(92px,24vw,112px);height:clamp(92px,24vw,112px);border-radius:50%;border:2px solid var(--border);box-shadow:0 10px 40px var(--glow)}
h1{font-size:clamp(2.6rem,9vw,3.6rem);line-height:1.12;margin:22px 0 8px;letter-spacing:-.02em;background:linear-gradient(92deg,var(--fg) 30%,var(--accent) 70%,var(--accent2));-webkit-background-clip:text;background-clip:text;color:transparent}
.typing{color:var(--accent);font-size:1.02rem;min-height:1.7em;margin:2px 0 0;font-weight:600}.cursor{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}.tagline{font-size:clamp(1.02rem,4.2vw,1.18rem);color:var(--muted);margin:0}
.intro{max-width:600px;margin:20px auto 0;color:var(--muted);text-wrap:balance}
.cta{display:flex;gap:12px;justify-content:center;flex-wrap:wrap;margin-top:28px}
.btn{border:1px solid var(--border);border-radius:999px;padding:10px 22px;min-height:44px;display:inline-flex;align-items:center;justify-content:center;background:var(--btn);color:var(--fg);font-weight:600;backdrop-filter:blur(8px);transition:transform .18s ease,border-color .18s ease}
.btn:hover{text-decoration:none;transform:translateY(-2px);border-color:var(--accent)}
.btn.primary{background:linear-gradient(92deg,var(--accent),var(--accent2));border-color:transparent;color:#fff}
.stats{display:grid;grid-template-columns:repeat(3,1fr);max-width:520px;margin:44px auto 8px;text-align:center}
.stat b{display:block;font-size:1.45rem;line-height:1.25}
.stat span{color:var(--muted);font-size:.85rem}
section{margin-top:clamp(30px,6vw,48px);animation:rise .8s ease both}
h2{font-size:1.4rem;margin:0 0 18px;display:flex;align-items:center;gap:12px}
h2::after{content:"";flex:1;height:1px;background:var(--soft)}
.badges{display:flex;flex-wrap:wrap;gap:10px;justify-content:center;padding:12px 10px;background:var(--card);border:1px solid var(--border);border-radius:18px;backdrop-filter:blur(10px)}
.badge{display:inline-flex;align-items:center;gap:5px;padding:4px 10px;border-radius:999px;background:var(--soft);border:1px solid var(--border);font-size:12px;font-weight:600;transition:transform .2s ease,border-color .2s ease}
.badge:hover{transform:translateY(-2px);border-color:var(--accent)}
.badge svg{flex:none}
.badge i{width:9px;height:9px;border-radius:50%}


.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,250px),1fr));gap:14px}
.card{display:block;background:var(--card);border:1px solid var(--border);border-radius:16px;padding:18px 20px;color:var(--fg);backdrop-filter:blur(10px);transition:transform .2s ease,border-color .2s ease,box-shadow .2s ease}
.card:hover{transform:translateY(-4px);border-color:var(--accent);box-shadow:0 14px 34px var(--glow);text-decoration:none}
.card h3{margin:0 0 6px;font-size:1.02rem}
.card .meta{color:var(--accent);font-size:.85rem;margin-top:10px}.card p{margin:0;color:var(--muted);font-size:.93rem}
.snake{width:100%;height:auto;display:block}.snake-panel{padding:10px 12px}.panel{background:var(--card);border:1px solid var(--border);border-radius:16px;padding:18px 20px;backdrop-filter:blur(10px)}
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

.card{padding:16px 18px}
.snake{width:100%;height:auto;display:block}.snake-panel{padding:10px 12px}.panel{padding:12px 10px}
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
.readme-card .typing{color:var(--accent);font-size:1.02rem;min-height:1.7em;margin:2px 0 0;font-weight:600}.cursor{animation:blink 1s steps(1) infinite}@keyframes blink{50%{opacity:0}}.tagline{font-size:clamp(1.05rem,2.4vw,1.3rem);color:var(--fg);font-weight:600}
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
<h1 data-zh="春天的冰" data-en="SpringIce">春天的冰</h1>
<p class="tagline">__TAGLINE__</p>
<p class="typing"><span id="typing"></span><span class="cursor">|</span></p>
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
<source media="(prefers-color-scheme: dark)" srcset="/snake-dark.svg?v=20261218b">
<img class="snake" src="/snake.svg?v=20261218b" alt="contribution snake" loading="lazy" decoding="async">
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

var phrases={zh:['博客引擎','Cloudflare 优选加速','独立图床','零服务器 · 全托管'],en:['Blog engine','Cloudflare preferred-IP','Image hosting','Zero servers · All on GitHub']};
var pi=0,ci=0,del=false,typingEl=document.getElementById('typing');
function typeTick(){
  var lang=document.documentElement.lang==='en'?'en':'zh';
  var word=phrases[lang][pi%phrases[lang].length];
  typingEl.textContent=word.slice(0,ci);
  if(!del){ci++;if(ci>word.length){del=true;setTimeout(typeTick,1600);return;}}
  else{ci--;if(ci===0){del=false;pi++;}}
  setTimeout(typeTick,del?38:95);
}
if(typingEl&&!window.matchMedia('(prefers-reduced-motion: reduce)').matches)typeTick();
else if(typingEl)typingEl.textContent=phrases.zh[0];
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
            text=data.decode("utf-8").replace('viewBox="-16 -32 880 192" width="880" height="192"','viewBox="-8 -8 864 144" width="864" height="144"')
            (INDEX.parent/name.replace("github-contribution-grid-","")).write_text(text,encoding="utf-8")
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
