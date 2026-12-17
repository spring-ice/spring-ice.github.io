"""Generate index.html from the spring-ice profile README and repos API.

Single source of truth: spring-ice/spring-ice README.md.
This site repo only renders it; no cross-repo push is needed.
"""

import html
import json
import os
import re
import urllib.request
from pathlib import Path

README_URL = "https://raw.githubusercontent.com/spring-ice/spring-ice/main/README.md"
API_URL = "https://api.github.com/users/spring-ice/repos?per_page=100&sort=updated"
EXCLUDED = {"spring-ice", "spring-ice.github.io"}
INDEX = Path(__file__).resolve().parent.parent / "index.html"


def fetch(url, accept):
    headers = {"User-Agent": "spring-ice-site-sync", "Accept": accept}
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        headers["Authorization"] = "Bearer " + token
    request = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(request) as response:
        return response.read().decode("utf-8")


def section(readme, title):
    match = re.search(
        r"^## " + re.escape(title) + r"\s*$(.*?)(?=^## |\Z)",
        readme,
        re.MULTILINE | re.DOTALL,
    )
    return match.group(1).strip() if match else ""


def parse_readme(readme):
    tagline_match = re.search(r"\*\*(.+?)\*\*", readme)
    tagline = tagline_match.group(1).strip() if tagline_match else ""
    if not tagline:
        tagline = "Building in Rust · Cloudflare · Open Source"

    about = ""
    for line in section(readme, "About").splitlines():
        line = line.strip()
        if line and not line.startswith(("-", "#", "<")):
            about = line
            break

    tech = re.findall(r"!\[([^\]]+)\]\(", section(readme, "Tech Stack"))
    tech = [name for name in tech if name.lower() != "metrics"]
    if not tech:
        tech = ["Rust", "Cloudflare", "Linux", "Docker", "Git"]
    return tagline, about, tech


def fetch_projects():
    repos = json.loads(fetch(API_URL, "application/vnd.github+json"))
    projects = [
        repo
        for repo in repos
        if not repo.get("fork") and repo.get("name") not in EXCLUDED
    ]
    projects.sort(key=lambda repo: repo.get("updated_at") or "", reverse=True)
    return projects


def render(tagline, about, tech, projects):
    items = []
    for repo in projects:
        name = html.escape(repo["name"])
        url = html.escape(repo["html_url"], quote=True)
        description = html.escape(repo.get("description") or "—")
        language = html.escape(repo.get("language") or "—")
        items.append(
            "      <li>\n"
            + '        <a href="' + url + '">' + name + "</a>\n"
            + "        <p>" + description + "</p>\n"
            + '        <span class="lang">' + language + "</span>\n"
            + "      </li>"
        )
    if not items:
        items.append("      <li><p>No projects yet.</p></li>")

    page = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>SpringIce</title>
<meta name="description" content="__TAGLINE__">
<style>
  :root { color-scheme: dark; }
  * { box-sizing: border-box; }
  body {
    margin: 0; padding: 2.5rem 1.25rem;
    background: #0d1117; color: #e6edf3;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif;
    line-height: 1.6;
  }
  main { max-width: 720px; margin: 0 auto; }
  h1 { font-size: 2.5rem; margin: 0 0 .25rem; }
  h2 { font-size: 1.25rem; margin: 2.25rem 0 .75rem; border-bottom: 1px solid #30363d; padding-bottom: .4rem; }
  .tagline { color: #8b949e; font-weight: 600; margin: 0 0 1rem; }
  .tech { color: #8b949e; }
  a { color: #58a6ff; text-decoration: none; }
  a:hover { text-decoration: underline; }
  ul { list-style: none; margin: 0; padding: 0; }
  li { border: 1px solid #30363d; border-radius: 8px; padding: 1rem; margin-bottom: .75rem; background: #161b22; }
  li a { font-weight: 600; font-size: 1.05rem; }
  li p { margin: .35rem 0; color: #c9d1d9; }
  .lang { color: #8b949e; font-size: .875rem; }
  footer { margin-top: 2.5rem; color: #8b949e; font-size: .9rem; }
</style>
</head>
<body>
<main>
  <h1>SpringIce</h1>
  <p class="tagline">__TAGLINE__</p>
__ABOUT__
  <h2>Tech Stack</h2>
  <p class="tech">__TECH__</p>
  <h2>Projects</h2>
  <ul>
__PROJECTS__
  </ul>
  <footer>
    <a href="https://github.com/spring-ice">github.com/spring-ice</a>
  </footer>
</main>
</body>
</html>
"""
    about_html = "  <p>" + html.escape(about) + "</p>" if about else ""
    page = page.replace("__TAGLINE__", html.escape(tagline))
    page = page.replace("__ABOUT__", about_html)
    page = page.replace("__TECH__", html.escape(" · ".join(tech)))
    page = page.replace("__PROJECTS__", "\n".join(items))
    return page


def main():
    readme = fetch(README_URL, "text/plain")
    tagline, about, tech = parse_readme(readme)
    projects = fetch_projects()
    INDEX.write_text(render(tagline, about, tech, projects), encoding="utf-8")


if __name__ == "__main__":
    main()
