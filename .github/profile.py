"""Render Tokyo Night cards from public GitHub data with the repository token."""
from collections import Counter
from datetime import date
from html import escape
import json
from pathlib import Path
import subprocess

query = """
query($cursor: String) {
  user(login: "kujin66") {
    repositories(first: 100, after: $cursor, ownerAffiliations: OWNER,
                 privacy: PUBLIC, isFork: false) {
      pageInfo { hasNextPage endCursor }
      nodes { languages(first: 100) { edges { size node { name } } } }
    }
    contributionsCollection {
      totalCommitContributions totalPullRequestContributions totalIssueContributions
      contributionCalendar { weeks { contributionDays { date contributionCount } } }
    }
  }
}
"""
repos = []
args = ["gh", "api", "graphql", "-F", "query=@-"]
while True:
    response = subprocess.check_output(args, input=query, text=True, encoding="utf-8")
    user = json.loads(response)["data"]["user"]
    page = user["repositories"]
    repos.extend(page["nodes"])
    if not page["pageInfo"]["hasNextPage"]:
        break
    args = args[:5] + ["-f", "cursor=" + page["pageInfo"]["endCursor"]]

assets = Path("assets")
assets.mkdir(exist_ok=True)
cyan, blue, purple, green, muted = "#7dcfff", "#7aa2f7", "#bb9af7", "#9ece6a", "#a9b1d6"


def text(x, y, label, color=muted, size=16, anchor="start"):
    return (f'<text x="{x}" y="{y}" fill="{color}" font-size="{size}" '
            f'text-anchor="{anchor}">{escape(str(label))}</text>')


def card(name, title, content, width=440, height=208):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
           f'viewBox="0 0 {width} {height}" font-family="DejaVu Sans, sans-serif">'
           f'<title>{escape(title)}</title>'
           '<rect width="100%" height="100%" rx="14" fill="#1a1b26"/>'
           + text(24, 36, title, cyan, 19) + content + "</svg>\n")
    (assets / f"{name}.svg").write_text(svg, encoding="utf-8")


activity = user["contributionsCollection"]
metrics = [
    ("Commits", activity["totalCommitContributions"]),
    ("Pull requests", activity["totalPullRequestContributions"]),
    ("Issues opened", activity["totalIssueContributions"]),
]
rows = "".join(text(24, 80 + i * 43, label) +
               text(414, 80 + i * 43, value, purple, 20, "end")
               for i, (label, value) in enumerate(metrics))
card("stats", "GitHub  /  Past year", rows)

languages = Counter()
for repo in repos:
    for edge in repo["languages"]["edges"]:
        languages[edge["node"]["name"]] += edge["size"]
ranked = languages.most_common(3)
if len(languages) > 3:
    ranked.append(("Other", sum(n for _, n in languages.most_common()[3:])))
if not ranked:
    raise ValueError("No public language data")
rows = ""
for i, (name, size) in enumerate(ranked):
    pct = 100 * size / languages.total()
    y = 74 + i * 36
    color = [blue, purple, cyan, green][i]
    rows += text(24, y, name) + text(414, y, f"{pct:.1f}%", color, 16, "end")
    rows += f'<rect x="24" y="{y+8}" width="{3.9*pct:.1f}" height="4" rx="2" fill="{color}"/>'
card("languages", "Languages  /  Non-fork code by size", rows)

weeks = activity["contributionCalendar"]["weeks"]
counts = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks]
peak = max(1, max(counts))
plot = ""
for level in (0, peak):
    y = 170 - level * 107 / peak
    plot += text(42, y + 5, level, muted, 13, "end")
    plot += f'<path d="M52 {y}H870" stroke="#364263"/>'
for i, week in enumerate(weeks):
    x = 54 + i * 808 / (len(weeks) - 1)
    h = 107 * counts[i] / peak
    color = purple if counts[i] == peak else blue
    plot += f'<rect x="{x:.1f}" y="{170-h:.1f}" width="9" height="{h:.1f}" rx="3" fill="{color}"/>'
    if i % 8 == 0:
        day = date.fromisoformat(week["contributionDays"][0]["date"])
        plot += text(x, 194, day.strftime("%b %d"), muted, 13, "middle")
card("activity", "Weekly contributions  /  Past year", plot, 900, 212)
