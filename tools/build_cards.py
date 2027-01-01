"""Build the animated header and project cards for the GitHub profile README.

Reads the profile and the pinned repositories from the GitHub GraphQL API (real descriptions,
languages, stars and forks) and writes SVGs to cards/light/ and cards/dark/, plus the project
section of README.md between the PROJECTS markers.

    python tools/build_cards.py            # token from $GITHUB_TOKEN, else `gh auth token`

Standard library only. The animations are CSS inside each SVG and stop for viewers who ask
their system for reduced motion.
"""
from __future__ import annotations

import html
import json
import math
import os
import random
import re
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LOGIN = "flushRoyale"
TAGLINE = "Credit risk, measured in the tails."
RED = "#c8102e"
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"

THEMES = {
    "light": dict(bg="#ffffff", ink="#1f2328", mut="#59636e", line="#d1d9e0", soft="#f6f8fa", accent=RED),
    "dark": dict(bg="#0d1117", ink="#f0f6fc", mut="#9198a1", line="#3d444d", soft="#151b23", accent="#ff5a6e"),
}

QUERY = """{ user(login:"%s"){ name bio websiteUrl
  pinnedItems(first:6){ nodes{ ... on Repository{ name description url homepageUrl stargazerCount forkCount
    primaryLanguage{name color}
    languages(first:6, orderBy:{field:SIZE,direction:DESC}){ totalSize edges{ size node{ name color } } } } } } } }"""


def token() -> str:
    t = os.environ.get("GITHUB_TOKEN")
    if t:
        return t
    return subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, check=True).stdout.strip()


def fetch() -> dict:
    req = urllib.request.Request("https://api.github.com/graphql",
                                 data=json.dumps({"query": QUERY % LOGIN}).encode(),
                                 headers={"Authorization": f"bearer {token()}",
                                          "User-Agent": "profile-card-builder"})
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.load(r)
    if "errors" in out:
        raise RuntimeError(out["errors"])
    return out["data"]["user"]


def esc(s) -> str:
    return html.escape(str(s), quote=True)


def wrap(text: str, width: int, lines: int) -> list[str]:
    """Greedy word wrap by character count; the last line gets an ellipsis if cut."""
    words, out, cur = text.split(), [], ""
    for w in words:
        if len(cur) + len(w) + (1 if cur else 0) <= width:
            cur = f"{cur} {w}".strip()
        else:
            out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    if len(out) > lines:
        out = out[:lines]
        out[-1] = out[-1].rstrip(".,;:") + "…"
    return out


TITLES = {"perfil-credit-bolivia": "Perfil Credit Bolivia", "poker-variance-lab": "Poker Variance Lab",
          "vpp-value-study": "VPP Value Study", "credit-growth-latam": "Credit and Growth in Latin America",
          "statistical-consequences-of-fat-tails": "Statistical Consequences of Fat Tails"}
# Profile rule: the ECON 630 partner is "a classmate" on Jhon's own pages (his name stays in that repo).
DESC_FIX = [("final project with Ian Dougherty", "final project with a classmate")]


def pretty(name: str) -> str:
    return TITLES.get(name, name.replace("-", " "))


def description(repo: dict) -> str:
    d = repo.get("description") or ""
    for a, b in DESC_FIX:
        d = d.replace(a, b)
    return d


REDUCED = "@media (prefers-reduced-motion: reduce){*{animation:none!important}}"


# --------------------------------------------------------------------------- header
def swan(x0: float, y0: float, scale: float) -> str:
    """The black swan made of smaller black swans (layout from tools/make_swan.py)."""
    sw = json.loads((ROOT / "tools" / "swan.json").read_text(encoding="utf-8"))
    copies = sorted(sw["copies"], key=lambda c: -c[2])
    uses = "".join(f'<use href="#sw" class="b" style="animation-delay:{0.035 * i:.3f}s" '
                   f'transform="translate({x:.2f} {y:.2f}) scale({s:.4f})"/>' for i, (x, y, s) in enumerate(copies))
    return (f'<defs><path id="sw" d="{sw["path"]}"/></defs>'
            f'<g transform="translate({x0} {y0}) scale({scale})"><use href="#sw" class="ghost"/>{uses}</g>')


def header(user: dict, t: dict) -> str:
    W, H = 1200, 300
    site = (user.get("websiteUrl") or "").replace("https://", "").rstrip("/")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(user['name'])}: {esc(TAGLINE)} A black swan made of smaller black swans.">
<style>
.n{{font:800 76px {FONT};fill:#fff;letter-spacing:-1.5px}}
.t{{font:600 30px {FONT};fill:#fff}}
.s{{font:400 21px {FONT};fill:#ffe3e7}}
.w{{font:600 21px {FONT};fill:#fff}}
.ghost{{fill:#000;opacity:.16}}
.b{{fill:#0b0b0b;opacity:0;animation:swan 10s ease-in-out infinite}}
.in{{opacity:0;animation:fade .9s ease-out forwards}}
.d1{{animation-delay:.15s}}.d2{{animation-delay:.45s}}.d3{{animation-delay:.75s}}
@keyframes swan{{0%{{opacity:0}}6%,78%{{opacity:1}}90%,100%{{opacity:0}}}}
@keyframes fade{{from{{opacity:0;transform:translateY(8px)}}to{{opacity:1;transform:none}}}}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}.b,.in{{opacity:1!important}}}}
</style>
<rect width="{W}" height="{H}" rx="14" fill="{RED}"/>
<text class="n in d1" x="56" y="118">{esc(user['name'])}</text>
<text class="t in d2" x="58" y="170">{esc(TAGLINE)}</text>
<text class="s in d3" x="58" y="212">{esc(user.get('bio') or '')}</text>
<text class="w in d3" x="58" y="252">{esc(site)} ↗</text>
{swan(810, 22, 1.78)}
</svg>
"""


# --------------------------------------------------------------------------- per-project animations
def anim_poker(t):
    """A bankroll random walk with its confidence band: luck around a small edge."""
    rnd = random.Random(4)
    y, pts = 0.0, []
    for i in range(60):
        y += 0.35 + rnd.gauss(0, 2.2)
        pts.append((i * 2.6, y))
    lo = min(p[1] for p in pts)
    hi = max(p[1] for p in pts)
    path = "M" + " L".join(f"{x:.1f},{70 - 60 * (v - lo) / (hi - lo):.1f}" for x, v in pts)
    band = f"M0,70 L156,{70 - 60 * (0.35 * 60 - lo) / (hi - lo):.1f}"
    return f"""<path d="{band}" stroke="{t['mut']}" stroke-dasharray="4 4" fill="none" stroke-width="1.5"/>
<path class="draw" d="{path}" stroke="{t['accent']}" fill="none" stroke-width="2.5" pathLength="1"/>"""


def anim_perfil(t):
    """Monthly cash-flow bars rising against the lender's policy line."""
    hs = [38, 52, 30, 61, 47, 56, 24, 58, 50]
    bars = "".join(f'<rect class="grow" style="animation-delay:{.12 * i:.2f}s" x="{i * 17}" y="{72 - h}" width="11" height="{h}" rx="2" fill="{t["accent"] if h >= 32 else t["mut"]}"/>' for i, h in enumerate(hs))
    return bars + f'<line x1="-4" x2="154" y1="40" y2="40" stroke="{t["ink"]}" stroke-dasharray="5 4" stroke-width="1.5"/><text x="154" y="34" text-anchor="end" class="lbl">policy</text>'


def anim_vpp(t):
    """Two independently built models drawing the same line: 110 of 110 rows agree."""
    pts = [(i * 7.5, 45 - 22 * math.sin(i / 3.2) + 6 * math.sin(i / 1.3)) for i in range(21)]
    path = "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return f"""<path class="draw" d="{path}" stroke="{t['accent']}" fill="none" stroke-width="5" opacity=".35" pathLength="1"/>
<path class="draw late" d="{path}" stroke="{t['ink']}" fill="none" stroke-width="1.8" stroke-dasharray="1" pathLength="1"/>
<text x="150" y="86" text-anchor="end" class="lbl">R and Python: 110/110</text>"""


def anim_growth(t):
    """Country-years appearing around a flat line: an effect indistinguishable from zero."""
    rnd = random.Random(7)
    dots = "".join(f'<circle class="pop" style="animation-delay:{.08 * i:.2f}s" cx="{rnd.uniform(4, 150):.1f}" cy="{45 + rnd.gauss(0, 14):.1f}" r="3" fill="{t["accent"]}" opacity="0"/>' for i in range(26))
    return dots + f'<line x1="0" x2="154" y1="45" y2="45" stroke="{t["ink"]}" stroke-width="2"/><text x="154" y="86" text-anchor="end" class="lbl">effect ≈ 0</text>'


def anim_fattails(t):
    """A running average that looks settled until one observation moves it."""
    rnd = random.Random(3)
    s, pts = 0.0, []
    for i in range(1, 61):
        x = (1 - rnd.random()) ** (-1 / 1.16)
        if i == 44:
            x = 60.0
        s += x
        pts.append((i * 2.55, s / i))
    hi = max(p[1] for p in pts)
    path = "M" + " L".join(f"{x:.1f},{72 - 62 * v / hi:.1f}" for x, v in pts)
    return f"""<path class="draw" d="{path}" stroke="{t['accent']}" fill="none" stroke-width="2.5" pathLength="1"/>
<text x="154" y="86" text-anchor="end" class="lbl">the average, as data arrive</text>"""


def anim_default(t):
    return "".join(f'<rect class="grow" style="animation-delay:{.15 * i:.2f}s" x="{i * 30}" y="{72 - h}" width="20" height="{h}" rx="3" fill="{t["accent"]}"/>' for i, h in enumerate([20, 44, 32, 60, 38]))


ANIMS = {"poker-variance-lab": anim_poker, "perfil-credit-bolivia": anim_perfil, "vpp-value-study": anim_vpp,
         "credit-growth-latam": anim_growth, "statistical-consequences-of-fat-tails": anim_fattails}


def card(repo: dict, t: dict) -> str:
    W, H = 600, 250
    desc = wrap(description(repo), 45, 5)
    langs = repo["languages"]["edges"]
    total = repo["languages"]["totalSize"] or 1
    x, bar, legend = 28, "", ""
    for i, e in enumerate(langs):
        w = 544 * e["size"] / total
        color = e["node"]["color"] or t["mut"]
        bar += f'<rect class="lang" style="animation-delay:{.1 * i:.1f}s" x="{x:.1f}" y="196" width="{max(w, 1.5):.1f}" height="8" fill="{color}"/>'
        x += w
    lx = 28
    for e in langs[:3]:
        name = e["node"]["name"]
        pct = 100 * e["size"] / total
        if pct < 1:
            continue
        legend += f'<circle cx="{lx + 5}" cy="226" r="5" fill="{e["node"]["color"] or t["mut"]}"/><text x="{lx + 15}" y="231" class="meta">{esc(name)} {pct:.0f}%</text>'
        lx += 15 + 9.2 * len(f"{name} {pct:.0f}%") + 18
    stars = f'★ {repo["stargazerCount"]}   ⑂ {repo["forkCount"]}'
    demo = '<text x="572" y="40" text-anchor="end" class="tag">live demo</text>' if repo.get("homepageUrl") else ""
    lines = "".join(f'<text x="28" y="{88 + 22 * i}" class="d">{esc(l)}</text>' for i, l in enumerate(desc))
    anim = ANIMS.get(repo["name"], anim_default)(t)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="{esc(pretty(repo['name']))}: {esc(description(repo))}">
<style>
.h{{font:700 24px {FONT};fill:{t['ink']}}}
.d{{font:400 16px {FONT};fill:{t['mut']}}}
.meta{{font:400 15px {FONT};fill:{t['mut']}}}
.lbl{{font:400 12px {FONT};fill:{t['mut']}}}
.tag{{font:600 13px {FONT};fill:{t['accent']}}}
.draw{{stroke-dasharray:1;stroke-dashoffset:1;animation:draw 6s ease-in-out infinite}}
.late{{animation-delay:.6s}}
.grow{{transform-box:fill-box;transform-origin:bottom;transform:scaleY(0);animation:grow 6s ease-out infinite}}
.pop{{animation:pop 6s ease-out infinite}}
.lang{{transform-box:fill-box;transform-origin:left;transform:scaleX(0);animation:lang 1.2s ease-out forwards}}
@keyframes draw{{0%{{stroke-dashoffset:1}}50%,85%{{stroke-dashoffset:0}}100%{{stroke-dashoffset:0;opacity:0}}}}
@keyframes grow{{0%{{transform:scaleY(0)}}25%,85%{{transform:scaleY(1)}}100%{{transform:scaleY(1);opacity:0}}}}
@keyframes pop{{0%{{opacity:0}}10%,85%{{opacity:.8}}100%{{opacity:0}}}}
@keyframes lang{{to{{transform:scaleX(1)}}}}
@media (prefers-reduced-motion: reduce){{*{{animation:none!important}}.draw{{stroke-dashoffset:0}}.grow,.lang{{transform:none}}.pop{{opacity:.8}}}}
</style>
<clipPath id="c"><rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12"/></clipPath>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="{t['bg']}"/>
<rect x="0" y="0" width="6" height="{H}" fill="{t['accent']}" clip-path="url(#c)"/>
<rect x=".5" y=".5" width="{W - 1}" height="{H - 1}" rx="12" fill="none" stroke="{t['line']}"/>
<text x="28" y="48" class="h">{esc(pretty(repo['name']))}</text>{demo}
{lines}
<g transform="translate(418,88)">{anim}</g>
<rect x="28" y="196" width="544" height="8" rx="4" fill="{t['soft']}"/>{bar}
{legend}<text x="572" y="231" text-anchor="end" class="meta">{stars}</text>
</svg>
"""


# --------------------------------------------------------------------------- README section
def picture(path: str, alt: str, width: str, href: str) -> str:
    # multi-line on purpose: GitHub's renderer splits <a><picture><img> apart when it is on one line
    return (f'<a href="{href}">\n<picture>\n'
            f'<source media="(prefers-color-scheme: dark)" srcset="cards/dark/{path}">\n'
            f'<img src="cards/light/{path}" width="{width}" alt="{esc(alt)}">\n</picture>\n</a>')


def section(user: dict, repos: list[dict]) -> str:
    cells = [picture(r["name"] + ".svg", pretty(r["name"]) + ": " + description(r), "48%", r["url"]) for r in repos]
    return '<p align="center">\n' + "\n".join(cells) + "\n</p>"


def main():
    user = fetch()
    repos = [r for r in user["pinnedItems"]["nodes"] if r]
    for name, t in THEMES.items():
        d = ROOT / "cards" / name
        d.mkdir(parents=True, exist_ok=True)
        (d / "header.svg").write_text(header(user, t), encoding="utf-8")
        for r in repos:
            (d / f"{r['name']}.svg").write_text(card(r, t), encoding="utf-8")
    readme = ROOT / "README.md"
    text = readme.read_text(encoding="utf-8")
    block = "<!-- PROJECTS:START -->\n" + section(user, repos) + "\n<!-- PROJECTS:END -->"
    if "<!-- PROJECTS:START -->" in text:
        text = re.sub(r"<!-- PROJECTS:START -->.*?<!-- PROJECTS:END -->", lambda _: block, text, flags=re.S)
        readme.write_text(text, encoding="utf-8")
    print(f"wrote header + {len(repos)} cards x {len(THEMES)} themes")


if __name__ == "__main__":
    main()
