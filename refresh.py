# [INPUT]: portrait.txt、GitHub 公开 API、可选的 GITHUB_TOKEN
# [OUTPUT]: 深色和浅色主题的 GitHub 主页 SVG
# [POS]: README 的图片生成入口，由 GitHub Actions 定时调用
# [PROTOCOL]: Update this header on change, then check AGENTS.md

import json
import os
import re
from datetime import datetime, timezone
from html import escape
from itertools import groupby
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


ROOT = Path(__file__).resolve().parent
LOGIN = "SVolsa"
API = "https://api.github.com"
PORTRAIT_COLOR_KEYS = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ+-"
PORTRAIT_INK = ".,:;+=*#%@"
THEMES = {
    "light": ("#f6f8fa", "#24292f", "#57606a", "#953800", "#0969da", "#116329"),
    "dark": ("#161b22", "#c9d1d9", "#8b949e", "#ffa657", "#a5d6ff", "#7ee787"),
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


def render_portrait(portrait, theme):
    palette_line, *portrait_rows = portrait.splitlines()
    scale, offset = (0.86, 32) if theme == "dark" else (0.72, 12)
    palette = []
    for color in palette_line.split():
        channels = (int(color[index:index + 2], 16) for index in (0, 2, 4))
        palette.append("#" + "".join(f"{round(channel * scale + offset):02x}" for channel in channels))

    drawing = []
    for index, row in enumerate(portrait_rows):
        glyphs, colors = row.split("|")
        if theme == "light":
            glyphs = glyphs.translate(str.maketrans(PORTRAIT_INK, PORTRAIT_INK[::-1]))
        column = 0
        y = 34 + index * 12.8
        cells = []
        runs = []
        for color, matched in groupby(zip(glyphs, colors, strict=True), key=lambda cell: cell[1]):
            glyph_run = "".join(glyph for glyph, _ in matched)
            x = 19 + column * 6.9
            width = len(glyph_run) * 6.9
            column += len(glyph_run)
            if color != " ":
                fill = palette[PORTRAIT_COLOR_KEYS.index(color)]
                cells.append(f'<path fill="{fill}" d="M{x:g} {y - 10:g}h{width:g}v12.8h-{width:g}z"/>')
                runs.append(f'<tspan x="{x:g}" fill="{fill}">{escape(glyph_run)}</tspan>')
        opacity = 0.56 if theme == "dark" else 0.25
        drawing.append(f'    <g fill-opacity="{opacity}">{"".join(cells)}</g>')
        drawing.append(f'    <text y="{y:g}">{"".join(runs)}</text>')
    return "\n".join(drawing)


def render(portrait, stats, theme):
    background, ink, muted, amber, blue, green = THEMES[theme]
    days, repos, stars, commits, followers = stats
    fields = (
        ("Name", "Volsa", amber),
        ("Bio", "love u forever", amber),
        ("Web", "volsa.dev", green),
        ("Uptime", f"{days:,}d on GitHub", amber),
        ("Repos", f"{repos:,}", blue),
        ("Stars", f"{stars:,}", blue),
        ("Commits*", f"{commits:,}", blue),
        ("Followers", f"{followers:,}", blue),
    )
    field_rows = []
    for index, (label, value, color) in enumerate(fields):
        y = 102 + index * 34 + (44 if index >= 4 else 0)
        leader = "&#160;" + "." * (21 - len(label)) + "&#160;"
        field_rows.append(
            f'    <text x="482" y="{y}"><tspan fill="{color}">{label}</tspan>'
            f'<tspan fill="{muted}">{leader}</tspan>{escape(value)}</text>'
        )
    output = "\n".join(field_rows)
    drawing = render_portrait(portrait, theme)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="985" height="507" viewBox="0 0 985 507" role="img" aria-labelledby="title description">
  <title id="title">Volsa (@SVolsa)</title>
  <desc id="description">ASCII portrait of Volsa's GitHub avatar. love u forever. Account age: {days:,}d. Public repositories: {repos:,}. Stars received: {stars:,}. Indexed public commits: {commits:,}. Followers: {followers:,}.</desc>
  <rect width="985" height="507" rx="12" fill="{background}"/>
  <g font-family="Consolas, 'Liberation Mono', monospace" font-size="11.5" font-weight="700" xml:space="preserve" aria-hidden="true">
{drawing}
  </g>
  <g fill="{ink}" font-family="Consolas, 'Liberation Mono', monospace" font-size="19">
    <text x="482" y="53" fill="{green}" font-weight="700">volsa@github<tspan fill="{muted}"> ---------------------------</tspan></text>
    <text x="482" y="240" fill="{muted}">-- Public GitHub stats -----------------</text>
{output}
    <text x="482" y="466" fill="{muted}" font-size="14">* Public commits indexed by GitHub Search</text>
  </g>
</svg>
'''


def main():
    portrait = (ROOT / "portrait.txt").read_text(encoding="ascii")
    stats = profile_values()
    images = {name: render(portrait, stats, name) for name in THEMES}
    for name, svg in images.items():
        (ROOT / f"volsa-fetch-{name}.svg").write_text(svg, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
