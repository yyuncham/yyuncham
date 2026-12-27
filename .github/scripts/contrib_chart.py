"""Draw assets/contributions.svg: a tall pastel chart of daily contributions over the last year.

Uses GitHub's contribution calendar, the same data as the profile's green grid, so private
contributions are counted when "Include private contributions" is on in the profile settings.
Needs GITHUB_TOKEN in the environment. Standard library only.
"""
import datetime
import json
import os
import urllib.request

LOGIN = os.environ.get("PROFILE_LOGIN", "yyuncham")
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                   "assets", "contributions.svg")

QUERY = """query($login:String!){user(login:$login){contributionsCollection{contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""


def fetch():
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "profile-contrib-chart"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    cal = data["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    return cal["totalContributions"], days


def weekly(days):
    """Sum the days into weeks, so the line is smooth enough to read."""
    weeks = []
    for i in range(0, len(days), 7):
        chunk = days[i:i + 7]
        weeks.append((chunk[0][0], sum(c for _, c in chunk)))
    return weeks


def smooth_path(pts, floor):
    """Catmull-Rom curve through the points, as cubic Bezier segments; never dips below floor."""
    d = "M %.1f %.1f" % pts[0]
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        c1 = (c1[0], min(c1[1], floor))
        c2 = (c2[0], min(c2[1], floor))
        d += " C %.1f %.1f, %.1f %.1f, %.1f %.1f" % (c1 + c2 + p2)
    return d


def draw(total, days):
    W, H = 900, 340
    L, R, T, B = 56, 24, 78, 44
    weeks = weekly(days)
    top = max(max(c for _, c in weeks), 1)
    step = 5 if top <= 25 else 10 if top <= 60 else 25
    ymax = ((top + step - 1) // step) * step
    pw, ph = W - L - R, H - T - B

    def xy(i, c):
        return (L + pw * i / max(len(weeks) - 1, 1), T + ph * (1 - c / ymax))

    pts = [xy(i, c) for i, (_, c) in enumerate(weeks)]
    line = smooth_path(pts, T + ph)
    area = line + " L %.1f %.1f L %.1f %.1f Z" % (pts[-1][0], T + ph, pts[0][0], T + ph)

    grid, labels = [], []
    for v in range(0, ymax + 1, step):
        y = T + ph * (1 - v / ymax)
        grid.append('<line x1="%d" y1="%.1f" x2="%d" y2="%.1f" class="g"/>' % (L, y, W - R, y))
        labels.append('<text x="%d" y="%.1f" class="ax" text-anchor="end">%d</text>' % (L - 10, y + 4, v))

    months, seen = [], set()
    for i, (date, _) in enumerate(weeks):
        dt = datetime.date.fromisoformat(date)
        key = (dt.year, dt.month)
        if key in seen or dt.day > 7 or i == 0:
            seen.add(key)
            continue
        seen.add(key)
        x = xy(i, 0)[0]
        months.append('<text x="%.1f" y="%d" class="ax" text-anchor="middle">%s</text>'
                      % (x, H - 16, dt.strftime("%b")))

    best_i = max(range(len(weeks)), key=lambda i: weeks[i][1])
    bx, by = pts[best_i]
    dots = "".join('<circle cx="%.1f" cy="%.1f" r="2.6" class="d"/>' % p for p in pts)
    return """<svg xmlns="http://www.w3.org/2000/svg" width="%(W)d" height="%(H)d" viewBox="0 0 %(W)d %(H)d">
<defs>
  <linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff5fa"/><stop offset="1" stop-color="#f6efff"/></linearGradient>
  <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f29cc2" stop-opacity="0.55"/><stop offset="1" stop-color="#d9c2f0" stop-opacity="0.08"/></linearGradient>
  <linearGradient id="stroke" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#f29cc2"/><stop offset="1" stop-color="#b07cc6"/></linearGradient>
</defs>
<style>
  text { font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Helvetica, Arial, sans-serif; }
  .t { font-size: 20px; font-weight: 700; fill: #b07cc6; }
  .s { font-size: 13px; fill: #8a7898; }
  .n { font-size: 30px; font-weight: 800; fill: #6b4c7a; }
  .ax { font-size: 11px; fill: #9a86a8; }
  .g { stroke: #efe2f3; stroke-width: 1; }
  .d { fill: #ffffff; stroke: #c08ad6; stroke-width: 1.4; }
</style>
<rect x="0.5" y="0.5" width="%(W1)d" height="%(H1)d" rx="14" fill="url(#bg)" stroke="#f3c6e8"/>
<text x="%(L)d" y="38" class="t">🌸 Contributions in the last year</text>
<text x="%(L)d" y="58" class="s">Every contribution counted, private repositories included · weekly totals</text>
<text x="%(NX)d" y="48" class="n" text-anchor="end">%(total)s</text>
%(grid)s
%(labels)s
<path d="%(area)s" fill="url(#fill)"/>
<path d="%(line)s" fill="none" stroke="url(#stroke)" stroke-width="3" stroke-linecap="round"/>
%(dots)s
<circle cx="%(bx).1f" cy="%(by).1f" r="5.5" fill="#f29cc2" stroke="#ffffff" stroke-width="2"/>
%(months)s
</svg>
""" % dict(W=W, H=H, W1=W - 1, H1=H - 1, L=L, NX=W - R, total="{:,}".format(total),
           grid="\n".join(grid), labels="\n".join(labels), area=area, line=line, dots=dots,
           bx=bx, by=by, months="\n".join(months))


if __name__ == "__main__":
    total, days = fetch()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write(draw(total, days))
    print("wrote %s (%d contributions)" % (OUT, total))
