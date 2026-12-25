"""Render the profile with public GitHub data. Run from the repository root."""
import base64
import json
import math
import os
import random
import re
import sys
from collections import Counter
from datetime import date
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen

USER = "amal-antony-alex"
BG, PANEL, INK, SOFT, PINK, CYAN, PURPLE, RED = (
    "#070c1e", "#101832", "#edf2ff", "#cad5ef", "#f06fb0", "#91d9ff", "#ac8afa", "#fa465c"
)
BLUE = "#739bff"
QUERY = """
{user(login:"amal-antony-alex"){
  followers {totalCount}
  repositories(first:100,privacy:PUBLIC,ownerAffiliations:OWNER,orderBy:{field:PUSHED_AT,direction:DESC}){
    nodes {name stargazerCount pushedAt primaryLanguage{name}
      languages(first:25,orderBy:{field:SIZE,direction:DESC}){edges{size node{name}}}}
  }
  contributionsCollection {
    totalCommitContributions totalPullRequestContributions totalIssueContributions
    contributionCalendar {weeks {contributionDays {date contributionCount}}}
  }
}}
"""


def fetch():
    request = Request("https://api.github.com/graphql", json.dumps({"query": QUERY}).encode(),
                      {"Authorization": "Bearer " + os.environ["GH_TOKEN"]})
    with urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise RuntimeError(result["errors"])
    return result["data"]["user"]


def box(x, y, w, h, color, radius=0, opacity=1):
    return (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{radius}" '
            f'fill="{color}" opacity="{opacity}"/>')


def label(x, y, value, size=13, color=INK, anchor="start", bold=False):
    # Keep small labels legible when GitHub scales a panel below 860 px.
    size = {11: 13, 12: 14, 13: 15, 14: 16, 15: 16}.get(size, size)
    if color == PINK:
        color = "#ff9bcb"
    return (f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" '
            f'text-anchor="{anchor}" font-weight="{700 if bold else 500}">{escape(str(value))}</text>')


def dot(x, y, radius, color, opacity=1):
    return f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{radius}" fill="{color}" opacity="{opacity}"/>'


def backdrop(width, height):
    return (f'<defs><linearGradient id="night" x2="1" y2=".35">'
            '<stop stop-color="#101937"/><stop offset=".34" stop-color="#070c1e"/>'
            '<stop offset=".72" stop-color="#141332"/><stop offset="1" stop-color="#210f27"/>'
            '</linearGradient></defs>' + box(0, 0, width, height, "url(#night)", 10))


def save(name, height, body, width=860):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'font-family="Segoe UI, Arial, sans-serif">\n' + backdrop(width, height)
           + "\n" + "\n".join(body) + "\n</svg>\n")
    Path(f"assets/{name}.svg").write_text(svg, encoding="utf8")


def motion(kind, delay, *items):
    """Stagger groups on a 20 ms grid without hiding their static fallback."""
    return f'<g class="{kind}" style="animation-delay:{delay * 20}ms">' + "".join(items) + "</g>"


def sequence(seconds, effects):
    rules = []
    for effect in effects.split():
        if effect == "beat":
            frames = [(i, "opacity:" + (".25" if i % 2 else "1")) for i in range(seconds+1)]
        else:
            start, finish, duration, extra = {
                "pop": ("opacity:0;transform:scale(.2)", "opacity:1;transform:scale(1)", .45,
                        [(.27, "opacity:1;transform:scale(1.18)")]),
                "fade": ("opacity:0;transform:translateY(6px)", "opacity:1;transform:translateY(0)", .45, []),
                "flip": ("opacity:0;transform:scaleX(0)", "opacity:1;transform:scaleX(1)", .6,
                         [(.36, "opacity:1;transform:scaleX(-.35)")]),
                "drop": ("opacity:0;transform:translateY(-70px)", "opacity:1;transform:translateY(0)", .5,
                         [(.3, "opacity:1;transform:translateY(4px)")]),
                "draw": ("stroke-dashoffset:180", "stroke-dashoffset:0", 2.1, []),
            }[effect]
            frames = [(0, start), *extra, (duration, finish), (seconds-1.7, finish),
                      (seconds-1.35, start), (seconds, start)]
        timing = "linear" if effect == "draw" else "ease-out"
        rules.append(f".{effect}{{transform-box:fill-box;transform-origin:center;"
                     f"animation:{effect} {seconds}s {timing} infinite backwards}}")
        steps = "".join(f"{t*100/seconds:.2f}%{{{value}}}" for t, value in frames)
        rules.append(f"@keyframes {effect}{{{steps}}}")
    return "<style>\n" + "\n".join(rules) + "\n@media(prefers-reduced-motion:reduce){g{animation:none!important}}</style>"


def heading(name, sub=""):
    seconds, effects = {"about": (13, " draw"), "stats": (12, " drop"),
                        "streak": (14, ""), "projects": (12, "")}[name]
    return [sequence(seconds, "pop fade" + effects), motion("pop", 0, box(30, 27, 13, 13, RED)),
            motion("fade", 4, label(52, 40, name, 17, bold=True)),
            motion("fade", 10, label(66 + 10 * len(name), 40, sub, 12, SOFT)) if sub else ""]


def pulse(attribute, values, duration, delay=0):
    return (f'<animate attributeName="{attribute}" values="{values}" dur="{duration}s" '
            f'begin="{delay}s" repeatCount="indefinite"/>')


def frame(height):
    return ('<defs><linearGradient id="edge"><stop stop-color="#598aff"/>'
            '<stop offset=".5" stop-color="#b56de2"/><stop offset="1" stop-color="#ef5686"/>'
            '<animateTransform attributeName="gradientTransform" type="rotate" from="0 .5 .5" '
            'to="360 .5 .5" dur="8s" repeatCount="indefinite"/></linearGradient></defs>'
            f'<rect x="1" y="1" width="858" height="{height-2}" rx="10" fill="none" '
            'stroke="url(#edge)" stroke-opacity=".6" stroke-width="1.5"/>')


data = json.loads(Path(sys.argv[1]).read_bytes()) if len(sys.argv) > 1 else fetch()
repos = sorted(data["repositories"]["nodes"], key=lambda r: (r["stargazerCount"], r["pushedAt"]), reverse=True)
counts = {r["name"]: r["stargazerCount"] for r in repos}
stars = sum(counts.values())
activity = data["contributionsCollection"]
days = sorted((date.fromisoformat(d["date"]), d["contributionCount"])
              for w in activity["contributionCalendar"]["weeks"] for d in w["contributionDays"])
total = sum(n for _, n in days)
runs, run = [], []
for day, n in days:
    if n:
        if not run:
            runs.append(run)
        run.append(day)
    else:
        run = []
best = max(runs, key=len, default=[])
current = run or (runs[-1] if runs and runs[-1][-1] == days[-2][0] else [])
languages = Counter()
for repo in repos:
    for edge in repo["languages"]["edges"]:
        languages[edge["node"]["name"]] += edge["size"]
parts = [(k, round(100 * v / sum(languages.values()))) for k, v in languages.most_common(4)]
parts = [(k, v) for k, v in parts if v]
if parts:
    remainder = 100 - sum(v for _, v in parts)
    if remainder > 0:
        parts.append(("Other", remainder))
    elif remainder < 0:
        parts[0] = (parts[0][0], parts[0][1] + remainder)
colors = [BLUE, PINK, CYAN, RED, PURPLE]

# A tilted spiral with fixed label positions so long repository names stay clear.
rng = random.Random(27)
art = ["""<defs>
<clipPath id="portrait"><circle cx="563" cy="189" r="32"/></clipPath>
<filter id="clouds" x="-15%" y="-25%" width="130%" height="150%" color-interpolation-filters="sRGB">
  <feTurbulence type="fractalNoise" baseFrequency=".024 .042" numOctaves="4" seed="9" result="noise"/>
  <feGaussianBlur in="SourceGraphic" stdDeviation="4.5" result="mist"/>
  <feDisplacementMap in="mist" in2="noise" scale="52" xChannelSelector="R" yChannelSelector="G"/>
</filter></defs>"""]
# Layer a tilted blue disc and warmer inner clouds behind the repository markers.
for key, tint in [("blue", "#235fff"), ("rose", "#f52f89"), ("violet", "#7e45ed"), ("ice", CYAN)]:
    art.append(f'<defs><radialGradient id="{key}"><stop stop-color="{tint}"/>'
               f'<stop offset="1" stop-color="{tint}" stop-opacity="0"/></radialGradient></defs>')
art.append('<g transform="translate(563 189) rotate(-17)">')
art.append('<ellipse rx="308" ry="138" fill="url(#blue)" opacity=".56"/>')
art.append('<g filter="url(#clouds)">')
for key, rx, ry, opacity in [("blue", 295, 115, .72), ("violet", 220, 90, .85),
                             ("rose", 153, 54, .78), ("ice", 103, 43, .8)]:
    art.append(f'<ellipse rx="{rx}" ry="{ry}" opacity="{opacity}" fill="url(#{key})"/>')
for radius, tint, width in [(256, "#347aff", 14), (219, BLUE, 5), (190, PURPLE, 12),
                            (150, PINK, 6), (95, "#ffadcf", 9)]:
    art.append(f'<ellipse rx="{radius}" ry="{radius*.36}" stroke="{tint}" '
               f'stroke-width="{width}" opacity=".44" fill="none"/>')
art.append('</g>')
for i in range(490):
    angle = rng.uniform(0, math.tau)
    radius = rng.choice([100, 160, 205, 248]) + rng.gauss(0, 16)
    art.append(dot(radius*math.cos(angle), .37*radius*math.sin(angle),
                   rng.choice([.4, .6, .9]), rng.choice([INK, CYAN, PURPLE]), .65))
art.append('<ellipse rx="109" ry="46" fill="url(#ice)" opacity=".65"/></g>')
twinkles = [(3.2, 1.6), (2.7, 1.8), (4.2, .4), (2.8, 2.5), (2.7, 1.6), (4.8, 1.7),
            (4.6, 1.1), (2.9, 2.9), (4.1, 2.3), (2.7, 2.6), (3.3, .2), (3.4, 2.3), (3.4, .3)]
for i in range(165):
    star = dot(rng.randrange(10, 850), rng.randrange(8, 372), rng.choice([.5, 1]), INK, .36)
    if i < len(twinkles):
        star = star[:-2] + ">" + pulse("opacity", ".15;.9;.15", *twinkles[i]) + "</circle>"
    art.append(star)
# Rotate within the disc so the outer stars stay inside the panel.
art.append('<g transform="translate(563 189) rotate(-17) scale(1 .39)"><g>'
           '<animateTransform attributeName="transform" type="rotate" from="0" '
           'to="360" dur="240s" repeatCount="indefinite"/>')
for arm in range(4):
    for i in range(360):
        r = 28 + i * .67 + rng.gauss(0, 6)
        a = arm * math.tau / 4 + r / 47 + rng.gauss(0, .12)
        tint = rng.choice([INK, CYAN, BLUE] if r > 180 else [INK, PURPLE, PINK])
        art.append(dot(r*math.cos(a), r*math.sin(a), rng.choice([.7, 1, 1.5]), tint, .69))
art.append("</g></g>")
avatar = base64.b64encode(Path(sys.argv[2]).read_bytes()).decode() if len(sys.argv) > 2 else None
if not avatar:
    with urlopen(f"https://avatars.githubusercontent.com/u/184850889?s=128", timeout=30) as image:
        avatar = base64.b64encode(image.read()).decode()
art += [dot(563, 189, 51, RED)[:-2] + ">" + pulse("opacity", ".16;.3;.16", 4) + "</circle>",
        dot(563, 189, 35, RED),
        f'<image x="531" y="157" width="64" height="64" clip-path="url(#portrait)" xlink:href="data:image/png;base64,{avatar}"/>',
        label(34, 52, "R E P O   G A L A X Y", 12, PINK, bold=True),
        label(34, 86, "@" + USER, 24, bold=True),
        label(34, 112, f"{stars} stars · {len(repos)} repositories", 15, SOFT),
        label(34, 134, "Each star is a repository, sized by its stars.", 11, SOFT),
        label(34, 224, "A R M S", 12, PINK, bold=True)]
for i, (lang, pct) in enumerate(parts):
    y = 250 + i * 24
    art += [dot(39, y-4, 4, colors[i]), label(52, y, lang), label(184, y, f"{pct}%", 13, SOFT, "end")]
for i, (repo, (x, y)) in enumerate(zip(repos, [(638, 118), (385, 108), (466, 274), (674, 230), (362, 203), (564, 324)])):
    n = repo["stargazerCount"]
    color = colors[i % 4]
    name = repo["name"]
    if len(name) > 26:
        name = name[:25] + "…"
    radius, peak = [(2.6, 3.1), (5.8, 6.8), (7.1, 8.4), (8.1, 9.6)][min(n, 3)]
    star = dot(x, y, radius, color)[:-2] + ">" + pulse(
        "r", f"{radius};{peak};{radius}", [3.2, 3.6, 4.9, 4, 4.5, 4][i]) + "</circle>"
    art += [dot(x, y, radius+8, color, .18), star, dot(x, y, 2, INK),
            box(x+12, y-12, 7.35*(len(name)+4)+9, 24, BG, 5, .98),
            label(x+16, y+5, f"{name} ★ {n}", 11, INK, bold=True)]
save("galaxy", 380, art + [frame(380)])

details = {
    "AEGIS-SOC-X": ("Investigates Wazuh alerts with Qwen", "and asks for approval before acting.", "Wazuh", "RAG"),
    "NexSentra": ("Brings threat detection and incident", "investigation to a self-hosted SOC.", "SOC", "threat intel"),
    "AI-Resume-Analyzer": ("Compares résumés with job descriptions", "and highlights missing skills.", "NLP", "Streamlit"),
    "Password-Manager": ("Stores passwords with AES encryption", "behind a master password.", "AES", "Java"),
    "Manufacturing-Plant-Network": ("Models a factory network with separate", "VLANs in Cisco Packet Tracer.", "Cisco", "VLANs"),
    "Telstra-AU-Cybersecurity-Job": ("Telstra Australia cybersecurity", "job simulation.", "security", "Python"),
}

art = ["""<style>
@keyframes driftA{0%,100%{opacity:.58}50%{opacity:.86;transform:translate(28px,-20px)}}
@keyframes driftB{0%,100%{opacity:.42}50%{opacity:.72;transform:translate(-24px,18px)}}
@keyframes driftC{0%,100%{opacity:.34}50%{opacity:.62;transform:translate(18px,-12px) scale(1.18)}}
.orb{transform-box:fill-box;transform-origin:center;animation:driftA 9s ease-in-out infinite}
.b{animation:driftB 11s ease-in-out 1.1s infinite}
.c{animation:driftC 13s ease-in-out .6s infinite}
@media(prefers-reduced-motion:reduce){.orb{animation:none}}
</style><defs><radialGradient id="aura"><stop stop-color="#567eff" stop-opacity=".24"/>
<stop offset="1" stop-color="#567eff" stop-opacity="0"/></radialGradient></defs>"""]
for kind, cx, cy in [("", 45, 65), ("b", 710, 60), ("c", 420, 280), ("b", 190, 435)]:
    art.append(f'<circle class="orb {kind}" cx="{cx}" cy="{cy}" r="155" fill="url(#aura)"/>')
art += [label(30, 40, "PROJECTS.LIST", 16, bold=True), label(180, 40, "./projects.sh --all", 12, SOFT),
       label(830, 40, "4 projects", 13, SOFT, "end")]
for i, repo in enumerate(repos[:4]):
    name = repo["name"]
    a, b, tag, other = details.get(name, ("Public GitHub repository", "", "GitHub", "public"))
    x, y = 24 + i % 2 * 412, 64 + i // 2 * 186
    delay = .25 + .15*i
    cursor = '<tspan fill="#f06fb0"> _' + pulse("opacity", "1;0;1", 1.2, round(delay+.4, 2)) + "</tspan>"
    art += [f'<g><animate attributeName="opacity" from="0" to="1" begin="{delay:.2f}s" '
            'dur=".5s" fill="freeze"/><set attributeName="opacity" to="0" begin="0s" '
            f'dur="{delay:.2f}s"/>', box(x, y, 400, 172, PANEL, 8), box(x, y, 400, 29, "#1a2448", 6),
            label(x+16, y+19, "• " + name, 12, SOFT),
            label(x+18, y+58, name, 16, bold=True).replace("</text>", cursor + "</text>"),
            label(x+18, y+79, a), label(x+18, y+96, b),
            label(x+18, y+125, f"● {tag}   ● {other}", 12, CYAN),
            label(x+18, y+151, f"★ {counts[name]}    updated {repo['pushedAt'][:10]}", 12, SOFT)]
    edges = repo["languages"]["edges"]
    if edges:
        pct = round(100 * max(e["size"] for e in edges) / sum(e["size"] for e in edges))
        offset = 0
        for j, edge in enumerate(sorted(edges, key=lambda e: -e["size"])[:5]):
            share = 100 * edge["size"] / sum(e["size"] for e in edges)
            if j == 4:
                share = 100 - offset
            begin = delay + .3 + .18*j
            art.append(f'<circle cx="{x+348}" cy="{y+91}" r="25" fill="none" stroke="{colors[j]}" '
                       f'stroke-width="5" pathLength="100" stroke-dasharray="{share} {100-share}" '
                       f'transform="rotate({offset*3.6-90} {x+348} {y+91})">'
                       f'<set attributeName="opacity" to="0" begin="0s" dur="{begin:.2f}s"/>'
                       f'<animate attributeName="opacity" from="0" to="1" begin="{begin:.2f}s" dur=".01s" fill="freeze"/>'
                       f'<animate attributeName="stroke-dasharray" from="0 100" to="{share} {100-share}" '
                       f'begin="{begin:.2f}s" dur=".6s" calcMode="spline" keyTimes="0;1" '
                       'keySplines=".3 0 .2 1" fill="freeze"/></circle>')
            offset += share
        art += [label(x+348, y+96, f"{pct}%", 13, INK, "middle"),
                label(x+348, y+140, max(edges, key=lambda e: e["size"])["node"]["name"], 11, SOFT, "middle")]
    if repo["pushedAt"][:10] == days[-1][0].isoformat():
        art.append(dot(x+382, y+15, 4, CYAN)[:-2] + ">" + pulse("opacity", "1;.25;1", 1.8) + "</circle>")
    art.append(f'<rect x="{x}" y="{y}" width="400" height="172" rx="8" fill="none" stroke="{BLUE if i in (0, 3) else PURPLE}" '
               'stroke-opacity=".45">' + pulse("stroke-opacity", ".45;.85;.45", 4.5, round(.25+.85*i, 2))
               + '</rect></g>')
save("brightest", 452, art + [frame(452)])
art = heading("about", "git log --graph")
for path in ["M36 84 V264", "M36 84 L52 120 V156 L36 192"]:
    art.append(motion("draw", 18, f'<path d="{path}" fill="none" stroke="{PINK}" '
                      'stroke-width="2" stroke-dasharray="180" pathLength="180"/>'))
rows = [
    ("build", "I build tools for security analysts.", "AEGIS-SOC-X"),
    ("focus", "I connect threat detection with human-approved response.", "NexSentra"),
    ("learn", "I study secure system design and applied machine learning.", "learning"),
    ("collab", "I welcome code reviews and open-source collaborators.", "open source"),
    ("active", f"{total} contributions in the past year", "GitHub"),
    ("init", "I started with software security and networking.", "since 2024"),
]
for i, (key, text, tail) in enumerate(rows):
    y = 89 + 36 * i
    node, key_time, message, date_time = [(18,22,26,28), (39,43,47,50), (59,64,67,71),
                                         (80,85,88,91), (101,105,110,113), (123,127,131,134)][i]
    art += [motion("pop", node, box(47 if i in (1, 2) else 31, y-10, 10, 10, CYAN if i in (1, 2) else PINK)),
            motion("fade", key_time, label(70, y, key, 13, PINK)),
            motion("fade", message, label(263 if not i else 137, y, text, 14)),
            motion("fade", date_time, label(830, y, tail, 12, SOFT, "end"))]
    if not i:
        art.append(motion("fade", 23, label(137, y, "(HEAD -> main)", 14, SOFT)))
save("about", 302, art)

art = heading("stats", "log scale")
metrics = [activity[f"total{k}Contributions"] for k in ("Commit", "PullRequest", "Issue")] + [stars, len(repos)]
for i, (name, n) in enumerate(zip(["commits", "PRs", "issues", "stars", "repos"], metrics)):
    x = 59 + 94*i
    height = round(12*math.log1p(n)/math.log1p(max(metrics + [1])))
    for j in range(height):
        cells = [box(x-30+k*10, 211-j*10.5, 8, 8, CYAN if j == height-1 else (BLUE, PURPLE, RED, PINK, PURPLE)[i], 1, round(.55+j*.04, 2))
                 for k in range(6)]
        art.append(motion("drop", round(12.5+15*i+4*j+.001), *cells))
    art += [motion("fade", round(23+15*i+4*height), label(x, 208-height*10.5, n, 16, INK, "middle", True)),
            motion("fade", 5, label(x, 242, name, 12, SOFT, "middle"))]
art += [motion("pop", 0, box(530, 27, 13, 13, RED)),
        motion("fade", 4, label(552, 40, "languages", 17, bold=True))]
for j in range(100):
    idx = next((i for i in range(len(parts)) if j < sum(v for _, v in parts[:i+1])), 0)
    art.append(motion("pop", round(12.5+j*1.3+.001), box(530+j%10*17, 65+j//10*17, 14, 14, colors[idx], 1)))
for i, (lang, pct) in enumerate(parts):
    delay = round(14.5*i+.01)
    art += [motion("pop", 18+delay, box(709, 68+i*28, 10, 10, colors[i])),
            motion("fade", 20+delay, label(728, 78+i*28, lang, 12)),
            motion("fade", 22+delay, label(838, 78+i*28, f"{pct}%", 12, SOFT, "end"))]
save("stats", 270, art)

art = heading("streak")
start = days[0][0]
for day, n in days:
    week, row = divmod((day-start).days + (start.weekday()+1)%7, 7)
    x = 64 + week * 11.5
    if day.day == 1:
        art.append(motion("fade", 8, label(x, 86, day.strftime("%b"), 11, SOFT)))
    shade = CYAN if day in best else ["#192545", "#344e98", "#7653c7", "#da4285", "#ff89ce"][min(n, 4)]
    cell = box(x, 96+row*11.5, 9, 9, shade, 1)
    if n:
        cell = motion("pop", round(15+week*2.1+row+.001), cell)
    art.append(cell)
    if day in best:
        art.append(motion("pop", 150+best.index(day)*5,
                          f'<rect x="{x-1}" y="{95+row*11.5}" width="11" height="11" '
                          f'fill="none" stroke="{INK}" rx="2"/>'))
for i, weekday in enumerate(["Mon", "Wed", "Fri"]):
    art.append(motion("fade", 8, label(56, 116+i*23, weekday, 11, SOFT, "end")))
art += [motion("fade", 70, label(704, 37, total, 22, bold=True)), motion("fade", 75, label(704, 57, "in the last year", 12, SOFT))]
for y, seq, name in [(94, current, "current"), (160, best, "longest")]:
    delay = 90 if y == 94 else 110
    art += [motion("fade", delay, label(704, y, f"{len(seq)} day" + ("s" if len(seq)!=1 else ""), 20, CYAN if seq == best else INK, bold=True)),
            motion("fade", delay+5, label(704, y+20, name + " streak", 12, SOFT))]
    if seq:
        art.append(motion("fade", delay+(7 if y == 94 else 8), label(704, y+38, f"{seq[0]:%b %d} – {seq[-1]:%b %d}", 11, SOFT)))
save("streak", 212, art)

save("projects", 62, heading("projects", "gh repo list"))
for name in ["AEGIS-SOC-X", "NexSentra", "AI-Resume-Analyzer", "Password-Manager"]:
    a, b, tag, other = details[name]
    lang = "Java" if name == "Password-Manager" else "Python"
    x = 60 + len(name)*11
    save(name, 162, [
        sequence(11, "pop fade beat"),
        motion("pop", 5, box(24, 26, 15, 17, PINK, 2), box(28, 28, 9, 10, BG)),
        motion("fade", 10, label(50, 40, name, 17, bold=True)),
        motion("fade", 15, box(x, 23, 61, 23, PANEL, 11), label(x+30, 39, "Public", 12, SOFT, "middle")),
        *(motion("beat", 12*j, box(352+j*12, 30, 9.5, 9.5, (BLUE, PURPLE, PINK, RED)[j], 2)) for j in range(4)),
        motion("fade", 23, label(24, 74, a, 15)), motion("fade", 29, label(24, 95, b, 15)),
        motion("pop", 38, dot(30, 131, 6, CYAN)), motion("fade", 40, label(42, 136, lang)),
        motion("fade", 45, label(107, 136, f"★ {counts[name]}", 13, SOFT)),
        motion("fade", 50, label(158, 136, f"#{tag}", 13, PINK)),
        motion("fade", 55, label(182+8*len(tag), 136, f"#{other}", 13, PINK))
    ], 424)

readme = Path("ReadMe.md")
summary = (f'<b>{len(repos)}</b> public repositories, <b>{stars}</b> stars, '
           f'<b>{total}</b> contributions in the last year, a longest streak of '
           f'<b>{len(best)}</b> days and <b>{data["followers"]["totalCount"]}</b> followers.')
content = re.sub(r"<!-- metrics -->.*?<!-- /metrics -->", f"<!-- metrics -->{summary}<!-- /metrics -->",
                 readme.read_text(encoding="utf8"))
readme.write_text(content, encoding="utf8")
