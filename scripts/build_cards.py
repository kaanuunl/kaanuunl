#!/usr/bin/env python3
"""Builds the monochrome, animated cards used in the profile README.

Writes into assets/, one file per GitHub theme (-dark / -light):
  stats-*.svg          pull requests, answers, issues, commits and stars
  languages-*.svg      share of code per language across public repositories
  contributions-*.svg  last year's contribution calendar
  quotes-*.svg         a few developer quotes that cross-fade in a loop

Only the Python standard library is used. Public data only: the API for
repositories and stats, and the public contributions page for the calendar.
The stats need GITHUB_TOKEN, which the daily workflow sets.
"""

import html
import json
import os
import re
import urllib.request
from datetime import date

USER = "kaanuunl"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
FONT = '"SF Pro Display", -apple-system, BlinkMacSystemFont, "Inter", "Segoe UI", "Helvetica Neue", Helvetica, Arial, sans-serif'
EASE = "cubic-bezier(0.22, 1, 0.36, 1)"

THEMES = {
    "dark": {
        "text": "#E6EDF3", "soft": "#8B949E", "faint": "#6E7681", "track": "#21262D",
        "bar": "#C9D1D9", "line": "#30363D",
        "heat": ["#161B22", "#30363D", "#6E7681", "#ADBAC7", "#F0F6FC"],
    },
    "light": {
        "text": "#1D1D1F", "soft": "#6E6E73", "faint": "#8C959F", "track": "#EAEEF2",
        "bar": "#3A3A3C", "line": "#D0D7DE",
        "heat": ["#EBEDF0", "#D0D7DE", "#8C959F", "#57606A", "#1F2328"],
    },
}

QUOTES = [
    ("Talk is cheap. Show me the code.", "Linus Torvalds"),
    ("Simplicity is prerequisite for reliability.", "Edsger W. Dijkstra"),
    ("Design is not just what it looks like and feels like. Design is how it works.", "Steve Jobs"),
    ("First, solve the problem. Then, write the code.", "John Johnson"),
    ("Make it work, make it right, make it fast.", "Kent Beck"),
    ("Programs must be written for people to read.", "Harold Abelson"),
]


def fetch(url, accept="application/vnd.github+json"):
    headers = {"User-Agent": "profile-cards", "Accept": accept}
    token = os.environ.get("GITHUB_TOKEN")
    if token and "api.github.com" in url:
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=30) as r:
        return r.read().decode("utf-8")


def stats():
    query = """query($login: String!) {
      user(login: $login) {
        merged: pullRequests(states: MERGED) { totalCount }
        contributed: repositoriesContributedTo(contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, PULL_REQUEST_REVIEW]) { totalCount }
        answers: repositoryDiscussionComments(onlyAnswers: true) { totalCount }
        issues { totalCount }
        year: contributionsCollection { totalCommitContributions }
        repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC, isFork: false) { nodes { stargazerCount } }
      }
    }"""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query, "variables": {"login": USER}}).encode(),
        headers={"User-Agent": "profile-cards", "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}"},
    )
    with urllib.request.urlopen(request, timeout=30) as r:
        reply = json.loads(r.read())
    if reply.get("errors"):
        raise RuntimeError(reply["errors"])
    user = reply["data"]["user"]
    return [
        ("Pull requests merged", user["merged"]["totalCount"]),
        ("Repositories contributed to", user["contributed"]["totalCount"]),
        ("Accepted answers", user["answers"]["totalCount"]),
        ("Issues opened", user["issues"]["totalCount"]),
        ("Commits in the last year", user["year"]["totalCommitContributions"]),
        ("Stars earned", sum(repo["stargazerCount"] for repo in user["repositories"]["nodes"])),
    ]


def languages():
    repos = json.loads(fetch(f"https://api.github.com/users/{USER}/repos?per_page=100&type=owner"))
    total = {}
    for repo in repos:
        if repo["fork"] or repo["name"] == USER:
            continue
        for lang, size in json.loads(fetch(repo["languages_url"])).items():
            total[lang] = total.get(lang, 0) + size
    whole = sum(total.values()) or 1
    ranked = sorted(total.items(), key=lambda kv: kv[1], reverse=True)[:6]
    return [(lang, size * 100 / whole) for lang, size in ranked]


def contributions():
    page = fetch(f"https://github.com/users/{USER}/contributions", accept="text/html")
    counts = {}
    for target, text in re.findall(r'<tool-tip[^>]*\bfor="([^"]+)"[^>]*>([^<]*)</tool-tip>', page):
        m = re.match(r"(\d+) contributions?", text)
        counts[target] = int(m.group(1)) if m else 0
    days = []
    for attrs in re.findall(r"<td([^>]*\bdata-date=\"[^\"]+\"[^>]*)>", page):
        day = re.search(r'data-date="([^"]+)"', attrs).group(1)
        level = int(re.search(r'data-level="(\d)"', attrs).group(1))
        cell = re.search(r'id="([^"]+)"', attrs).group(1)
        days.append((date.fromisoformat(day), level, counts.get(cell, 0)))
    days.sort()
    return days


def style(extra=""):
    return f"""<style>
    .sf {{ font-family: {FONT}; }}
    @keyframes rise {{ from {{ opacity: 0; transform: translateY(14px); }} to {{ opacity: 1; transform: translateY(0); }} }}
    @keyframes grow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
    @keyframes pop {{ from {{ opacity: 0; }} to {{ opacity: 1; }} }}{extra}
    @media (prefers-reduced-motion: reduce) {{ * {{ animation: none !important; opacity: 1 !important; transform: none !important; }} }}
  </style>"""


def stats_card(t, rows):
    w, h = 400, 230
    body = []
    for i, (label, value) in enumerate(rows):
        y = 74 + i * 25
        body.append(f"""
  <g style="opacity:0;animation:rise 0.9s {EASE} {0.35 + i * 0.08:.2f}s forwards">
    <text class="sf" x="24" y="{y}" font-size="15" font-weight="500" fill="{t['text']}">{html.escape(label)}</text>
    <text class="sf" x="376" y="{y}" font-size="15" font-weight="600" text-anchor="end" fill="{t['bar']}">{value:,}</text>
  </g>""")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="GitHub stats">
  <title>GitHub stats</title>
  {style()}
  <text class="sf" x="24" y="38" font-size="20" font-weight="700" letter-spacing="-0.4" fill="{t['text']}"
    style="opacity:0;animation:rise 0.9s {EASE} 0.15s forwards">GitHub stats</text>{''.join(body)}
</svg>
"""


def languages_card(t, langs):
    w, h = 480, 230
    rows = []
    for i, (lang, pct) in enumerate(langs):
        y = 74 + i * 25
        delay = 0.35 + i * 0.08
        width = max(2.0, 230 * pct / 100)
        rows.append(f"""
  <g style="opacity:0;animation:rise 0.9s {EASE} {delay:.2f}s forwards">
    <text class="sf" x="24" y="{y}" font-size="15" font-weight="500" fill="{t['text']}">{html.escape(lang)}</text>
    <rect x="150" y="{y - 9}" width="230" height="6" rx="3" fill="{t['track']}" />
    <rect x="150" y="{y - 9}" width="{width:.1f}" height="6" rx="3" fill="{t['bar']}"
      style="transform-origin:150px 0;transform:scaleX(0);animation:grow 1.2s {EASE} {delay + 0.15:.2f}s forwards" />
    <text class="sf" x="456" y="{y}" font-size="14" text-anchor="end" fill="{t['soft']}">{pct:.1f}%</text>
  </g>""")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Most used languages">
  <title>Most used languages</title>
  {style()}
  <text class="sf" x="24" y="38" font-size="20" font-weight="700" letter-spacing="-0.4" fill="{t['text']}"
    style="opacity:0;animation:rise 0.9s {EASE} 0.15s forwards">Most used languages</text>{''.join(rows)}
</svg>
"""


def contributions_card(t, days):
    cell, gap = 13, 3
    left, top = 40, 62
    first = days[0][0]
    sunday = first.toordinal() - first.isoweekday() % 7  # weeks start on Sunday, like GitHub
    weeks = [((d.toordinal() - sunday) // 7, d.isoweekday() % 7, d, level, count) for d, level, count in days]
    ncols = max(c for c, *_ in weeks) + 1
    w = left + ncols * (cell + gap) + 20
    h = top + 7 * (cell + gap) + 46
    total = sum(c for *_, c in weeks)
    rects = []
    for col, row, d, level, count in weeks:
        delay = 0.3 + col * 0.018
        label = f"{count} contribution{'s' if count != 1 else ''} on {d.isoformat()}"
        rects.append(f'<rect x="{left + col * (cell + gap)}" y="{top + row * (cell + gap)}" width="{cell}" height="{cell}" rx="3" fill="{t["heat"][level]}" style="opacity:0;animation:pop 0.6s ease {delay:.2f}s forwards"><title>{label}</title></rect>')
    months, seen = [], set()
    for col, row, d, *_ in weeks:
        if row == 0 and d.day <= 7 and (d.year, d.month) not in seen:
            seen.add((d.year, d.month))
            months.append(f'<text class="sf" x="{left + col * (cell + gap)}" y="{top - 10}" font-size="12" fill="{t["soft"]}">{d.strftime("%b")}</text>')
    labels = "".join(
        f'<text class="sf" x="{left - 8}" y="{top + r * (cell + gap) + 10}" font-size="11" text-anchor="end" fill="{t["faint"]}">{name}</text>'
        for r, name in ((1, "Mon"), (3, "Wed"), (5, "Fri"))
    )
    legend_x = w - 20 - 5 * (cell + 4) - 74
    legend = "".join(
        f'<rect x="{legend_x + 34 + i * (cell + 4)}" y="{h - 30}" width="{cell}" height="{cell}" rx="3" fill="{c}" />'
        for i, c in enumerate(t["heat"])
    )
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{total} contributions in the last year">
  <title>{total} contributions in the last year</title>
  {style()}
  <text class="sf" x="{left}" y="30" font-size="18" font-weight="700" letter-spacing="-0.3" fill="{t['text']}"
    style="opacity:0;animation:rise 0.9s {EASE} 0.1s forwards">{total} contributions in the last year</text>
  <g style="opacity:0;animation:pop 0.8s ease 0.3s forwards">{''.join(months)}{labels}</g>
  {''.join(rects)}
  <g style="opacity:0;animation:pop 0.8s ease 1.2s forwards">
    <text class="sf" x="{legend_x + 26}" y="{h - 20}" font-size="12" text-anchor="end" fill="{t['soft']}">Less</text>
    {legend}
    <text class="sf" x="{legend_x + 34 + 5 * (cell + 4) + 4}" y="{h - 20}" font-size="12" fill="{t['soft']}">More</text>
  </g>
</svg>
"""


def wrap(text, limit=52):
    words, lines, cur = text.split(), [], ""
    for word in words:
        if len(cur) + len(word) + 1 > limit and cur:
            lines.append(cur)
            cur = word
        else:
            cur = f"{cur} {word}".strip()
    lines.append(cur)
    return lines


def quotes_card(t):
    w, h = 820, 150
    each = 6
    cycle = each * len(QUOTES)
    fade = 0.8 / cycle * 100
    css, groups = [], []
    for i, (quote, author) in enumerate(QUOTES):
        lines = wrap(f"\u201c{quote}\u201d")
        y0 = 62 if len(lines) == 1 else 50
        body = "".join(
            f'<text class="sf" x="{w // 2}" y="{y0 + n * 30}" font-size="22" font-weight="600" letter-spacing="-0.3" text-anchor="middle" fill="{t["text"]}">{html.escape(line)}</text>'
            for n, line in enumerate(lines)
        )
        by = y0 + len(lines) * 30 + 8
        groups.append(f'<g class="q{i}">{body}<text class="sf" x="{w // 2}" y="{by}" font-size="15" text-anchor="middle" fill="{t["soft"]}">\u2014 {html.escape(author)}</text></g>')
        start, end = i * each / cycle * 100, (i + 1) * each / cycle * 100
        css.append(f"""
    @keyframes q{i} {{
      0%, {start:.3f}% {{ opacity: 0; transform: translateY(8px); }}
      {start + fade:.3f}%, {end - fade:.3f}% {{ opacity: 1; transform: translateY(0); }}
      {end:.3f}%, 100% {{ opacity: 0; transform: translateY(-8px); }}
    }}
    .q{i} {{ opacity: 0; animation: q{i} {cycle}s linear infinite; }}""")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="Developer quotes">
  <title>Developer quotes</title>
  <style>
    .sf {{ font-family: {FONT}; }}{''.join(css)}
    @media (prefers-reduced-motion: reduce) {{ .q0 {{ animation: none; opacity: 1; }} }}
  </style>
  {''.join(groups)}
</svg>
"""


def main():
    numbers = stats()
    langs = languages()
    days = contributions()
    for mode, t in THEMES.items():
        with open(os.path.join(OUT, f"stats-{mode}.svg"), "w") as f:
            f.write(stats_card(t, numbers))
        with open(os.path.join(OUT, f"languages-{mode}.svg"), "w") as f:
            f.write(languages_card(t, langs))
        with open(os.path.join(OUT, f"contributions-{mode}.svg"), "w") as f:
            f.write(contributions_card(t, days))
        with open(os.path.join(OUT, f"quotes-{mode}.svg"), "w") as f:
            f.write(quotes_card(t))
    print("stats:", ", ".join(f"{label} {value}" for label, value in numbers))
    print("languages:", ", ".join(f"{l} {p:.1f}%" for l, p in langs))
    print("days:", len(days), "contributions:", sum(c for *_, c in days))


if __name__ == "__main__":
    main()
