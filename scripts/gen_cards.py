"""Build the GitHub stats cards for the profile README as SVG files.

Runs in GitHub Actions (see .github/workflows/profile-cards.yml) with the
built-in GITHUB_TOKEN, so the cards are hosted in this repo and never depend
on an outside stats service.

Usage: python scripts/gen_cards.py OUT_DIR
Env:   GITHUB_TOKEN, GH_USER (default: Hrituparno), MOCK=1 for offline preview
"""
import datetime as dt
import json
import os
import subprocess
import sys
import urllib.request
from html import escape
from pathlib import Path

USER = os.environ.get("GH_USER", "Hrituparno")
FONT = "Inter, 'Segoe UI', Ubuntu, 'Helvetica Neue', Arial, sans-serif"
BG, CARD_BORDER, TITLE, TEXT, MUTED = "#1a1b27", "#2a2e45", "#7aa2f7", "#c0caf5", "#565f89"
ACCENTS = ["#7aa2f7", "#bb9af7", "#7dcfff", "#9ece6a", "#e0af68", "#f7768e", "#ff9e64", "#73daca"]

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    repositories(ownerAffiliations: OWNER, isFork: false, first: 100, privacy: PUBLIC) {
      totalCount
      nodes {
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""


def fetch():
    if os.environ.get("MOCK"):
        import random
        random.seed(4)
        today = dt.date.today()
        days = [{"date": str(today - dt.timedelta(days=i)), "contributionCount": random.choice([0, 0, 1, 2, 3, 5, 8])}
                for i in range(364, -1, -1)]
        return {
            "followers": {"totalCount": 12}, "pullRequests": {"totalCount": 9},
            "repositories": {"totalCount": 8, "nodes": [
                {"stargazerCount": 1, "languages": {"edges": [
                    {"size": 90000, "node": {"name": "Python", "color": "#3572A5"}},
                    {"size": 40000, "node": {"name": "TypeScript", "color": "#3178c6"}},
                    {"size": 22000, "node": {"name": "JavaScript", "color": "#f1e05a"}},
                    {"size": 15000, "node": {"name": "HTML", "color": "#e34c26"}},
                    {"size": 9000, "node": {"name": "CSS", "color": "#563d7c"}},
                    {"size": 3000, "node": {"name": "Dockerfile", "color": "#384d54"}}]}}]},
            "contributionsCollection": {
                "totalCommitContributions": 412, "totalPullRequestContributions": 9,
                "totalIssueContributions": 3, "restrictedContributionsCount": 120,
                "contributionCalendar": {"totalContributions": sum(d["contributionCount"] for d in days),
                                         "weeks": [{"contributionDays": days}]}}}
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": USER}}).encode(),
        headers={"Authorization": f"bearer {os.environ['GITHUB_TOKEN']}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        payload = json.load(r)
    if "errors" in payload:
        raise SystemExit(f"GraphQL error: {payload['errors']}")
    return payload["data"]["user"]


def frame(w, h, title, body, icon=""):
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">
<style>
  .t{{font-size:18px;font-weight:700;fill:{TITLE}}} .l{{font-size:14px;fill:{TEXT}}} .m{{font-size:12px;fill:{MUTED}}}
  .v{{font-size:14px;font-weight:700;fill:{TEXT}}} .big{{font-size:30px;font-weight:800;fill:{TEXT}}}
  .row{{animation:in .6s ease backwards}}
  @keyframes in{{from{{opacity:0;transform:translateX(-8px)}}to{{opacity:1;transform:none}}}}
</style>
<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" fill="{BG}" stroke="{CARD_BORDER}"/>
<text x="24" y="36" class="t">{icon}{escape(title)}</text>
{body}
</svg>"""


def stats_card(u):
    c = u["contributionsCollection"]
    stars = sum(n["stargazerCount"] for n in u["repositories"]["nodes"])
    rows = [
        ("Commits (last year)", c["totalCommitContributions"] + c["restrictedContributionsCount"]),
        ("Pull requests", u["pullRequests"]["totalCount"]),
        ("Issues opened (last year)", c["totalIssueContributions"]),
        ("Public repositories", u["repositories"]["totalCount"]),
        ("Stars earned", stars),
    ]
    body = []
    for i, (label, val) in enumerate(rows):
        y = 74 + i * 26
        col = ACCENTS[i % len(ACCENTS)]
        body.append(f'<g class="row" style="animation-delay:{0.1 + i * 0.12:.2f}s">'
                    f'<circle cx="32" cy="{y - 5}" r="5" fill="{col}"/>'
                    f'<text x="48" y="{y}" class="l">{label}</text>'
                    f'<text x="326" y="{y}" class="v" text-anchor="end">{val:,}</text></g>')
    # contribution ring
    total = c["contributionCalendar"]["totalContributions"]
    body.append(f'''<g transform="translate(405 120)">
  <circle r="46" fill="none" stroke="{CARD_BORDER}" stroke-width="8"/>
  <circle r="46" fill="none" stroke="url(#g)" stroke-width="8" stroke-linecap="round" stroke-dasharray="289" stroke-dashoffset="40" transform="rotate(-90)"/>
  <text y="6" class="big" text-anchor="middle" style="font-size:24px">{total:,}</text>
  <text y="24" class="m" text-anchor="middle" style="font-size:10px">contributions</text>
</g>
<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#7aa2f7"/><stop offset="1" stop-color="#bb9af7"/></linearGradient></defs>''')
    return frame(480, 210, "GitHub Stats", "".join(body))


def langs_card(u):
    totals = {}
    for n in u["repositories"]["nodes"]:
        for e in n["languages"]["edges"]:
            name = e["node"]["name"]
            if name == "Jupyter Notebook":  # notebook JSON inflates byte counts
                continue
            col = e["node"]["color"] or "#7aa2f7"
            s, _ = totals.get(name, (0, col))
            totals[name] = (s + e["size"], col)
    top = sorted(totals.items(), key=lambda kv: -kv[1][0])[:6]
    grand = sum(v[0] for _, v in top) or 1
    body, x = [], 24
    body.append('<clipPath id="bar"><rect x="24" y="56" width="432" height="10" rx="5"/></clipPath><g clip-path="url(#bar)">')
    for name, (size, col) in top:
        w = 432 * size / grand
        body.append(f'<rect x="{x:.1f}" y="56" width="{w + 0.5:.1f}" height="10" fill="{col}"/>')
        x += w
    body.append("</g>")
    for i, (name, (size, col)) in enumerate(top):
        cx, cy = 24 + (i % 2) * 220, 100 + (i // 2) * 34
        body.append(f'<g class="row" style="animation-delay:{0.1 + i * 0.1:.2f}s">'
                    f'<circle cx="{cx + 6}" cy="{cy - 5}" r="6" fill="{col}"/>'
                    f'<text x="{cx + 20}" y="{cy}" class="l">{escape(name)}</text>'
                    f'<text x="{cx + 200}" y="{cy}" class="m" text-anchor="end">{100 * size / grand:.1f}%</text></g>')
    return frame(480, 210, "Most Used Languages", "".join(body))


def streak_card(u):
    days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"] for d in w["contributionDays"]]
    days.sort(key=lambda d: d["date"])
    longest = run = 0
    for d in days:
        run = run + 1 if d["contributionCount"] else 0
        longest = max(longest, run)
    current = 0
    for i, d in enumerate(reversed(days)):
        if d["contributionCount"]:
            current += 1
        elif i == 0:  # today not yet counted
            continue
        else:
            break
    total = u["contributionsCollection"]["contributionCalendar"]["totalContributions"]
    active = sum(1 for d in days if d["contributionCount"])
    cols = [("Total contributions", f"{total:,}", "past year", "#7aa2f7"),
            ("Current streak", f"{current}", "days in a row", "#ff9e64"),
            ("Longest streak", f"{longest}", "days", "#bb9af7"),
            ("Active days", f"{active}", "past year", "#9ece6a")]
    body = []
    for i, (label, val, unit, col) in enumerate(cols):
        cx = 24 + 238 * i + 107
        body.append(f'<g class="row" style="animation-delay:{0.1 + i * 0.15:.2f}s">'
                    f'<text x="{cx}" y="96" class="big" text-anchor="middle" style="fill:{col}">{val}</text>'
                    f'<text x="{cx}" y="122" class="l" text-anchor="middle">{label}</text>'
                    f'<text x="{cx}" y="142" class="m" text-anchor="middle">{unit}</text></g>')
        if i:
            body.append(f'<line x1="{24 + 238 * i}" y1="62" x2="{24 + 238 * i}" y2="146" stroke="{CARD_BORDER}"/>')
    stamp = dt.datetime.now(dt.timezone(dt.timedelta(hours=5, minutes=30))).strftime("Updated %d %b %Y")
    body.append(f'<text x="952" y="36" class="m" text-anchor="end">{stamp}</text>')
    return frame(976, 170, "Contribution Streak", "".join(body))


def main():
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    u = fetch()
    (out / "stats.svg").write_text(stats_card(u))
    (out / "langs.svg").write_text(langs_card(u))
    (out / "streak.svg").write_text(streak_card(u))
    # PNG copies display everywhere, including the GitHub mobile app
    for name in ("stats", "langs", "streak"):
        subprocess.run(["rsvg-convert", "--zoom", "2", "-o", str(out / f"{name}.png"), str(out / f"{name}.svg")], check=True)
    (out / "updated.txt").write_text(dt.datetime.now(dt.timezone.utc).isoformat())
    print("cards written to", out)


if __name__ == "__main__":
    main()
