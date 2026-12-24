# [INPUT]: portrait.txt、GitHub 公开 API、可选的 GITHUB_TOKEN
# [OUTPUT]: 深色和浅色主题的 GitHub 主页 SVG
# [POS]: README 的图片生成入口，由 GitHub Actions 定时调用
# [PROTOCOL]: Update this header on change, then check AGENTS.md

import json
import os
import re
from datetime import datetime, timezone
from html import escape
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
LOGIN = "SVolsa"
API = "https://api.github.com"
THEMES = {
    "light": ("#fcfcff", "#e7e5f0", "#262336", "#625c72", "#6745a4", "#176b65", "#8b4b23", "#544570"),
    "dark": ("#171522", "#343046", "#eeeaf8", "#b7afc8", "#c4a8f6", "#84d8c8", "#eeb886", "#c9b7e5"),
}


def github(path, *, authenticated=True):
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "SVolsa-profile",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    token = os.environ.get("GITHUB_TOKEN") if authenticated else None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    with urlopen(Request(f"{API}{path}", headers=headers), timeout=25) as response:
        return json.load(response), response.headers.get("Link", "")


def profile_values():
    user, _ = github(f"/users/{LOGIN}")
    stars = 0
    page = 1
    while True:
        repositories, links = github(f"/users/{LOGIN}/repos?type=owner&per_page=100&page={page}")
        stars += sum(repo["stargazers_count"] for repo in repositories)
        if not re.search(r'rel="next"', links):
            break
        page += 1

    query = urlencode({"q": f"author:{LOGIN} is:public", "per_page": 1})
    commit_search = f"/search/commits?{query}"
    commits, _ = github(commit_search)
    if commits["incomplete_results"] and os.environ.get("GITHUB_TOKEN"):
        commits, _ = github(commit_search, authenticated=False)
    if commits["incomplete_results"]:
        raise RuntimeError("GitHub returned an incomplete public commit count")

    created = datetime.fromisoformat(user["created_at"].replace("Z", "+00:00"))
    days = (datetime.now(timezone.utc).date() - created.date()).days
    return days, user["public_repos"], stars, commits["total_count"], user["followers"]


def render(portrait, stats, theme):
    background, border, ink, muted, lilac, teal, amber, art = THEMES[theme]
    days, repos, stars, commits, followers = stats
    fields = (
        ("Name", "Volsa", lilac),
        ("Bio", "love u forever", lilac),
        ("Web", "volsa.dev", teal),
        ("Uptime", f"{days:,}d on GitHub", amber),
        ("Repos", f"{repos:,}", lilac),
        ("Stars", f"{stars:,}", amber),
        ("Commits*", f"{commits:,}", teal),
        ("Followers", f"{followers:,}", lilac),
    )
    field_rows = []
    for index, (label, value, color) in enumerate(fields):
        y = 88 + index * 19 + (22 if index >= 4 else 0)
        leader = " " + "." * (14 - len(label)) + " "
        field_rows.append(
            f'    <text x="245" y="{y}"><tspan fill="{color}">{label}</tspan>'
            f'<tspan fill="{muted}">{leader}</tspan>{escape(value)}</text>'
        )
    output = "\n".join(field_rows)
    drawing = "\n".join(
        f'    <text x="20" y="{29 + index * 8.6:g}">{escape(row).replace(" ", "&#160;")}</text>'
        for index, row in enumerate(portrait.splitlines())
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="574" height="295" viewBox="0 0 574 295" role="img" aria-labelledby="title description">
  <title id="title">Volsa (@SVolsa)</title>
  <desc id="description">ASCII portrait of Volsa's GitHub avatar. love u forever. Account age: {days:,}d. Public repositories: {repos:,}. Stars received: {stars:,}. Indexed public commits: {commits:,}. Followers: {followers:,}.</desc>
  <rect x="0.5" y="0.5" width="573" height="294" fill="{background}" stroke="{border}"/>
  <g fill="{art}" font-family="Consolas, 'Liberation Mono', monospace" font-size="8.2" xml:space="preserve" style="white-space: pre" aria-hidden="true">
{drawing}
  </g>
  <g fill="{ink}" font-family="Consolas, 'Liberation Mono', monospace" font-size="13" xml:space="preserve" style="white-space: pre">
    <text x="245" y="43" font-size="15"><tspan fill="{teal}" font-weight="700">volsa@github</tspan><tspan fill="{muted}">:</tspan><tspan fill="{lilac}">~</tspan><tspan fill="{muted}">$ </tspan>profile</text>
    <text x="245" y="65" fill="{muted}">--------------------------------------</text>
    <text x="245" y="164" fill="{muted}">-- Public GitHub stats ---------------</text>
{output}
    <text x="245" y="271" fill="{muted}" font-size="10">* Public commits indexed by GitHub Search</text>
  </g>
</svg>
'''


def main():
    portrait = (ROOT / "portrait.txt").read_text(encoding="ascii")
    stats = profile_values()
    images = {name: render(portrait, stats, name) for name in THEMES}
    for name, svg in images.items():
        (ROOT / f"terminal-{name}.svg").write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
