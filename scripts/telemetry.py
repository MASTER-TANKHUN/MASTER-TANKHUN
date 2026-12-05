#!/usr/bin/env python3
"""
Redraws assets/telemetry.svg from the GitHub GraphQL API. Standard library only.

    GITHUB_TOKEN=... python scripts/telemetry.py

GH_LOGIN overrides the account (default MASTER-TANKHUN). If the API call fails
nothing is written, so the last good sheet stays up.
"""
import base64
import datetime as dt
import json
import os
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from sheet import Svg, prompt  # noqa: E402

ROOT = os.path.dirname(HERE)
FONTS = os.path.join(ROOT, "assets", "fonts")
LOGIN = os.environ.get("GH_LOGIN", "MASTER-TANKHUN")
QUERY = """query($login:String!){user(login:$login){
  repositories(first:100, ownerAffiliations:OWNER, privacy:PUBLIC, isFork:false){
    totalCount nodes{ stargazerCount languages(first:10, orderBy:{field:SIZE, direction:DESC}){
      edges{ size node{ name } } } } }
  contributionsCollection{ contributionCalendar{ totalContributions
    weeks{ contributionDays{ date contributionCount } } } } }}"""
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split()
W, X, S, LH = 1000, 24, 19, 30


def fetch(token):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": QUERY, "variables": {"login": LOGIN}}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json",
                 "User-Agent": "profile-telemetry"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors") or not body.get("data", {}).get("user"):
        raise RuntimeError(body.get("errors"))
    return body["data"]["user"]


def streaks(days):
    """days: [(date, count)] oldest first. Today may still be empty, so the
    current streak is allowed to end yesterday."""
    longest = run = 0
    for _, c in days:
        run = run + 1 if c else 0
        longest = max(longest, run)
    i = len(days) - 1
    if i >= 0 and days[i][1] == 0:
        i -= 1
    current = 0
    while i >= 0 and days[i][1] > 0:
        current += 1
        i -= 1
    return current, longest


def summarize(user):
    cal = user["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"][-52:]
    days = [(d["date"], d["contributionCount"]) for w in cal["weeks"] for d in w["contributionDays"]]
    current, longest = streaks(days)
    langs = {}
    for repo in user["repositories"]["nodes"]:
        for e in repo["languages"]["edges"]:
            langs[e["node"]["name"]] = langs.get(e["node"]["name"], 0) + e["size"]
    return {
        "total": cal["totalContributions"], "current": current, "longest": longest,
        "active": sum(1 for w in weeks if any(d["contributionCount"] for d in w["contributionDays"])),
        "repos": user["repositories"]["totalCount"],
        "stars": sum(r["stargazerCount"] for r in user["repositories"]["nodes"]),
        "weeks": [(w["contributionDays"][0]["date"], sum(d["contributionCount"] for d in w["contributionDays"]))
                  for w in weeks],
        "langs": sorted(langs.items(), key=lambda kv: -kv[1]),
    }


def faces(used):
    css = ""
    for k in sorted(used):
        with open(os.path.join(FONTS, f"{k}.woff"), "rb") as fh:
            data = base64.b64encode(fh.read()).decode()
        css += f'@font-face{{font-family:{k};src:url(data:font/woff;base64,{data}) format("woff")}}'
    return css


def render(t, today):
    with open(os.path.join(FONTS, "grid.json"), encoding="utf-8") as fh:
        adv = json.load(fh)["adv"]
    cw = adv * S
    alt = (f"telemetry, updated {today}: {t['total']:,} contributions in the last 12 months, "
           f"longest streak {t['longest']} days, {t['active']} of 52 weeks with commits, "
           f"{t['repos']} public repositories, {t['stars']} stars. Top languages: "
           + ", ".join(n for n, _ in t["langs"][:5]) + ".")
    s = Svg(W, 900, alt, faces, adv)
    t0, y = 0.2, 34
    t0, _ = prompt(s, X, y, "./telemetry --since 365d", S, t0)
    d = t0 + 0.1
    y += LH
    s.run(X, y, [(f"# GitHub GraphQL API · public, non-fork repos · redrawn daily · {today}", "dim", "m")], S, delay=d)
    rows = [("contributions", f"{t['total']:,}", ""), ("longest streak", str(t["longest"]), " days"),
            ("active weeks", str(t["active"]), " / 52"), ("public repos", str(t["repos"]), ""),
            ("stars", str(t["stars"]), "")]
    y += 10
    for i, (k, v, unit) in enumerate(rows):
        y += LH
        s.run(X, y, [(k.ljust(16), "dim", "m"), (v, "c", "mb"), (unit, "dim", "m")], S, delay=d + 0.08 * (i + 1))

    # commits per week, drawn as block bars
    weeks = t["weeks"]
    peak = max((c for _, c in weeks), default=0) or 1
    peak_i = max(range(len(weeks)), key=lambda i: (weeks[i][1], i)) if weeks else -1
    y += LH + 16
    s.run(X, y, [("commits / week", "fg", "mb"), (f"   peak {weeks[peak_i][1] if weeks else 0}", "a", "m")],
          S, delay=d + 0.6)
    top, base = y + 18, y + 168
    step = (W - 2 * X) / max(len(weeks), 1)
    bars, last = [], -99.0
    for i, (start, c) in enumerate(weeks):
        bx = X + i * step
        s.add(f'<rect x="{bx:.1f}" y="{base - 2}" width="{step - 4:.1f}" height="2" class="sh"/>')
        if c:
            h = max((base - top) * c / peak, 3)
            cls = "a" if i == peak_i else "g"
            bars.append(f'<rect x="{bx:.1f}" y="{base - h:.1f}" width="{step - 4:.1f}" height="{h:.1f}" class="{cls}"/>')
        dd = dt.date.fromisoformat(start)
        if (i == 0 or dd.month != dt.date.fromisoformat(weeks[i - 1][0]).month) and bx - last > 40:
            s.run(bx, base + 24, [(MONTHS[dd.month - 1], "dim", "m")], 15, delay=d + 0.7)
            last = bx
    s.add(f'<g class="ap" style="animation-delay:{d + 0.7:.2f}s">{"".join(bars)}</g>')

    # languages, as block meters
    y = base + 66
    s.run(X, y, [("languages", "fg", "mb")], S, delay=d + 0.9)
    total = sum(v for _, v in t["langs"]) or 1
    top5 = t["langs"][:5]
    other = total - sum(v for _, v in top5)
    cells = 30
    for i, (name, v) in enumerate(top5 + ([("other", other)] if other > 0 else [])):
        y += LH
        pct = v / total
        on = round(pct * cells)
        x = X + 14 * cw
        s.run(X, y, [(name.lower()[:12].ljust(14), "fg", "m")], S, delay=d + 1.0 + i * 0.06)
        meter = "".join(f'<rect x="{x + j * cw * 0.62:.1f}" y="{y - 14}" width="{cw * 0.62 - 2:.1f}" height="16" '
                        f'class="{"g" if j < on else "sh"}"/>' for j in range(cells))
        s.add(f'<g class="ap" style="animation-delay:{d + 1.0 + i * 0.06:.2f}s">{meter}</g>')
        s.run(x + cells * cw * 0.62 + 12, y, [(f"{pct * 100:4.0f}%", "c", "m")], S, delay=d + 1.0 + i * 0.06)
    s.cursor(X, y + LH + 6, S, d + 1.5)
    s.h = y + LH + 14
    return s.render()


def selfcheck():
    d = lambda *cs: [(str(i), c) for i, c in enumerate(cs)]  # noqa: E731
    assert streaks(d(1, 1, 0, 1, 1, 1, 0)) == (3, 3)  # today empty: streak may end yesterday
    assert streaks(d(1, 0, 1, 1)) == (2, 2)
    assert streaks(d(0, 0)) == (0, 0)


def main():
    selfcheck()
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        sys.exit("GITHUB_TOKEN is not set")
    t = summarize(fetch(token))
    today = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    out = os.path.join(ROOT, "assets", "telemetry.svg")
    with open(out, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(render(t, today))
    print(f"telemetry.svg: {t['total']} contributions, {t['repos']} repos, {len(t['langs'])} languages")


if __name__ == "__main__":
    main()
