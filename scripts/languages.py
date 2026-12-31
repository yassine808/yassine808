#!/usr/bin/env python3
"""Generate assets/languages.svg from GitHub's own language stats.

Counts every repository owned by the user, public and private, excluding
forks and third-party bundles that are not authored code. That is the same
byte count GitHub shows on each repo page, so the card stays accurate even
though most of the work lives in private repos.

Usage:
    python scripts/languages.py

Token: GITHUB_TOKEN env var, or the local `gh auth token`.
"""

from __future__ import annotations

import json
import os
import subprocess
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OWNER = "yassine808"
EXCLUDE = {"sa7bi-crack"}  # third-party bundle, not authored code
TOP = 6
WIDTH, HEIGHT = 320, 252
API = "https://api.github.com"

COLORS = {
    "TypeScript": "#3178c6",
    "Python": "#3572A5",
    "C++": "#f34b7d",
    "JavaScript": "#f1e05a",
    "HTML": "#e34c26",
    "CSS": "#563d7c",
    "SCSS": "#c6538c",
    "C#": "#178600",
    "AutoHotkey": "#6594b9",
    "Batchfile": "#C1F12E",
    "Shell": "#89e051",
    "PowerShell": "#012456",
    "Dart": "#00B4AB",
    "Java": "#b07219",
    "Tcl": "#e4cc98",
    "Other": "#8b949e",
}


def token() -> str:
    env = os.environ.get("GITHUB_TOKEN")
    if env:
        return env
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def get(url: str, tok: str):
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/vnd.github+json",
            "User-Agent": f"{OWNER}-profile-card",
        },
    )
    with urllib.request.urlopen(req) as resp:
        return json.load(resp)


def collect(tok: str) -> dict[str, int]:
    repos, page = [], 1
    while True:
        batch = get(f"{API}/user/repos?affiliation=owner&per_page=100&page={page}", tok)
        if not batch:
            return repos
        repos.extend(batch)
        page += 1


def totals(repos: list[dict], tok: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for repo in repos:
        if repo["fork"] or repo["name"] in EXCLUDE:
            continue
        for lang, size in get(f"{API}/repos/{repo['full_name']}/languages", tok).items():
            out[lang] = out.get(lang, 0) + size
    return out


def esc(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def render(sizes: dict[str, int]) -> str:
    ranked = sorted(sizes.items(), key=lambda kv: kv[1], reverse=True)
    top = ranked[:TOP]
    rest = sum(size for _, size in ranked[TOP:])
    if rest:
        top.append(("Other", rest))
    total = sum(size for _, size in top)
    pct = [(name, size, 100 * size / total) for name, size in top]

    bar_x, bar_y, bar_w, bar_h = 20, 44, 280, 8
    segments, offset = [], bar_x
    for name, _, share in pct:
        width = bar_w * share / 100
        segments.append(
            f'    <rect x="{offset:.2f}" y="{bar_y}" width="{width:.2f}" '
            f'height="{bar_h}" fill="{COLORS.get(name, COLORS["Other"])}"/>'
        )
        offset += width

    rows = []
    for index, (name, _, share) in enumerate(pct):
        y = 82 + index * 24
        rows.append(
            f'    <circle cx="26" cy="{y - 4}" r="5" fill="{COLORS.get(name, COLORS["Other"])}"/>\n'
            f'    <text x="38" y="{y}" class="name">{esc(name)}</text>\n'
            f'    <text x="300" y="{y}" class="pct" text-anchor="end">{share:.1f}%</text>'
        )

    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" role="img" aria-label="Most used languages: {', '.join(f'{n} {p:.1f}%' for n, _, p in pct)}">
  <title>Most Used Languages</title>
  <style>
    .title {{ font: 600 14px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #c9d1d9; }}
    .meta {{ font: 400 10px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #8b949e; }}
    .name {{ font: 400 12px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #c9d1d9; }}
    .pct {{ font: 400 12px -apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif; fill: #8b949e; }}
  </style>
  <rect x="0.5" y="0.5" width="{WIDTH - 1}" height="{HEIGHT - 1}" rx="10" fill="#0d1117" stroke="#30363d"/>
  <text x="20" y="28" class="title">Most Used Languages</text>
  <text x="300" y="28" class="meta" text-anchor="end">excl. forks</text>
  <defs><clipPath id="bar"><rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="4"/></clipPath></defs>
  <g clip-path="url(#bar)">
{chr(10).join(segments)}
  </g>
{chr(10).join(rows)}
  <text x="20" y="240" class="meta">github.com/{OWNER} - updated {stamp}</text>
</svg>
"""


def main() -> None:
    tok = token()
    login = get(f"{API}/user", tok)["login"]
    if login.lower() != OWNER.lower():
        raise SystemExit(f"token belongs to {login}, expected {OWNER}; refusing to write stats")
    repos = collect(tok)
    sizes = totals(repos, tok)
    if not sizes:
        raise SystemExit("no language data returned")

    ranked = sorted(sizes.items(), key=lambda kv: kv[1], reverse=True)
    grand = sum(sizes.values())
    for name, size in ranked[:10]:
        print(f"{name:<12} {100 * size / grand:5.1f}%  {size / 1024:9.0f} KB")

    out = Path(__file__).resolve().parent.parent / "assets" / "languages.svg"
    out.write_text(render(sizes), encoding="utf-8")
    print(f"\nwrote {out}")


if __name__ == "__main__":
    main()
