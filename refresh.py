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
    drawing = "\n".join(
        f'    <text x="27" y="{50 + index * 10}">{escape(row)}</text>'
        for index, row in enumerate(portrait.splitlines())
    )
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="640" height="312" viewBox="0 0 640 312" role="img" aria-labelledby="title description">
  <title id="title">Volsa (@SVolsa)</title>
  <desc id="description">ASCII portrait of Volsa's GitHub avatar. love u forever. GitHub account age {days:,}d, {repos:,} public repositories, {stars:,} stars received, {commits:,} indexed public commits, {followers:,} followers.</desc>
  <rect x="0.5" y="0.5" width="639" height="311" rx="15" fill="{background}" stroke="{border}"/>
  <g fill="{art}" font-family="Consolas, 'Liberation Mono', monospace" font-size="9.5" xml:space="preserve" style="white-space: pre" aria-hidden="true">
{drawing}
  </g>
  <g font-family="Consolas, 'Liberation Mono', monospace">
    <text x="274" y="54" fill="{ink}" font-size="25" font-weight="700">Volsa<tspan fill="{lilac}">@</tspan>github</text>
    <line x1="274" x2="610" y1="70" y2="70" stroke="{border}"/>
    <text x="274" y="99" fill="{lilac}" font-size="14">Bio</text>
    <text x="382" y="99" fill="{ink}" font-size="14">love u forever</text>
    <text x="274" y="125" fill="{teal}" font-size="14">Web</text>
    <text x="382" y="125" fill="{ink}" font-size="14">volsa.dev</text>
    <text x="274" y="151" fill="{amber}" font-size="14">Uptime</text>
    <text x="382" y="151" fill="{ink}" font-size="14">{days:,}d on GitHub</text>
    <text x="274" y="193" fill="{muted}" font-size="14">Public GitHub stats</text>
    <line x1="274" x2="610" y1="206" y2="206" stroke="{border}"/>
    <g font-size="12">
      <text x="274" y="232" fill="{lilac}">Repos</text>
      <text x="361" y="232" fill="{amber}">Stars</text>
      <text x="445" y="232" fill="{teal}">Commits*</text>
      <text x="539" y="232" fill="{lilac}">Followers</text>
    </g>
    <g fill="{ink}" font-size="16" font-weight="700">
      <text x="274" y="257">{repos:,}</text>
      <text x="361" y="257">{stars:,}</text>
      <text x="445" y="257">{commits:,}</text>
      <text x="539" y="257">{followers:,}</text>
    </g>
    <text x="274" y="282" fill="{muted}" font-size="10">* Public commits indexed by GitHub Search</text>
  </g>
</svg>
'''


def main():
    portrait = (ROOT / "portrait.txt").read_text(encoding="ascii")
    stats = profile_values()
    images = {name: render(portrait, stats, name) for name in THEMES}
    for name, svg in images.items():
        (ROOT / f"profile-{name}.svg").write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
