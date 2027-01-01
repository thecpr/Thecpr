#!/usr/bin/env python3
"""Generate a clean, seamless purple contribution-snake SVG.

Fetches the public contributions calendar, lays out a 53x7 grid, and
animates a glowing violet snake gliding in a smooth serpentine path
that stays inside the grid and loops seamlessly. Contribution cells
pulse as the snake passes over them.
"""
import os
import re
import sys
import urllib.request

USER = os.environ.get("GITHUB_USER", "thecpr")
COLS, ROWS = 53, 7
CELL, GAP, PAD = 12, 3, 14
STEP = CELL + GAP
W = PAD * 2 + COLS * STEP - GAP
H = PAD * 2 + ROWS * STEP - GAP
DUR = 14  # seconds per loop

THEMES = {
    "dark": {
        "empty": "#1b1f2a",
        "levels": ["#1b1f2a", "#2d2150", "#4b3391", "#7c53c9", "#b18cff"],
        "snake_a": "#c4a6ff",
        "snake_b": "#7c3aed",
        "glow": "#8b5cf6",
    },
    "light": {
        "empty": "#eceaf4",
        "levels": ["#eceaf4", "#d9ccf5", "#b79ced", "#8b63d9", "#6d28d9"],
        "snake_a": "#a371f7",
        "snake_b": "#6d28d9",
        "glow": "#8b5cf6",
    },
}


def fetch_levels():
    """Return list of (col,row,level) from the public calendar page."""
    url = f"https://github.com/users/{USER}/contributions"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")
    cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    if not cells:
        cells = [(d, l) for l, d in
                 re.findall(r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', html)]
    cells.sort()
    out = []
    # GitHub renders weeks as columns starting Sunday; approximate by
    # sequential position: index // 7 = column, index % 7 = row.
    start = max(0, len(cells) - COLS * ROWS)
    for i, (_, level) in enumerate(cells[start:]):
        out.append((i // ROWS, i % ROWS, int(level)))
    return out


def demo_levels():
    import random
    random.seed(7)
    return [(c, r, random.choice([0, 0, 0, 0, 1, 2, 3, 4]))
            for c in range(COLS) for r in range(ROWS)]


def center(c, r):
    return PAD + c * STEP + CELL / 2, PAD + r * STEP + CELL / 2


def path_points():
    """Serpentine path through every cell center, stays in grid."""
    pts = []
    for r in range(ROWS):
        cols = range(COLS) if r % 2 == 0 else range(COLS - 1, -1, -1)
        for c in cols:
            pts.append(center(c, r))
    return pts


def smooth_path(pts):
    """Catmull-Rom -> cubic bezier for a silky glide."""
    d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(len(pts) - 1):
        p0 = pts[max(i - 1, 0)]
        p1, p2 = pts[i], pts[i + 1]
        p3 = pts[min(i + 2, len(pts) - 1)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d += f" C {c1[0]:.1f} {c1[1]:.1f}, {c2[0]:.1f} {c2[1]:.1f}, {p2[0]:.1f} {p2[1]:.1f}"
    return d


def order_index(c, r):
    """Position of a cell along the serpentine path (0..COLS*ROWS-1)."""
    base = r * COLS
    return base + (c if r % 2 == 0 else COLS - 1 - c)


def render(theme_name, levels):
    t = THEMES[theme_name]
    level_map = {(c, r): l for c, r, l in levels}
    total = COLS * ROWS
    rects = []
    for c in range(COLS):
        for r in range(ROWS):
            lvl = level_map.get((c, r), 0)
            x, y = PAD + c * STEP, PAD + r * STEP
            fill = t["levels"][min(lvl, 4)]
            if lvl > 0:
                delay = DUR * order_index(c, r) / total
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{fill}">'
                    f'<animate attributeName="opacity" values="1;1;0.25;1" '
                    f'keyTimes="0;{delay/DUR:.4f};{min((delay+0.35)/DUR,1):.4f};1" '
                    f'dur="{DUR}s" repeatCount="indefinite"/></rect>'
                )
            else:
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" '
                    f'fill="{fill}" opacity="0.65"/>'
                )
    d = smooth_path(path_points())
    # Approx path length: serpentine across 53 cols, 7 rows.
    length = ROWS * (COLS - 1) * STEP + (ROWS - 1) * STEP
    snake_len = 150
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" aria-label="Contribution snake">
<defs>
<linearGradient id="snake" x1="0" y1="0" x2="1" y2="0">
<stop offset="0" stop-color="{t["snake_b"]}"/>
<stop offset="0.55" stop-color="{t["snake_a"]}"/>
<stop offset="1" stop-color="{t["snake_a"]}"/>
</linearGradient>
<filter id="glow" x="-20%" y="-60%" width="140%" height="220%">
<feGaussianBlur stdDeviation="3.2" result="b"/>
<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
</filter>
</defs>
{''.join(rects)}
<path d="{d}" fill="none" stroke="{t["glow"]}" stroke-width="9" stroke-linecap="round" opacity="0.28" filter="url(#glow)" stroke-dasharray="{snake_len} {length}">
<animate attributeName="stroke-dashoffset" from="{snake_len}" to="{-(length)}" dur="{DUR}s" repeatCount="indefinite"/>
</path>
<path d="{d}" fill="none" stroke="url(#snake)" stroke-width="7" stroke-linecap="round" stroke-dasharray="{snake_len} {length}">
<animate attributeName="stroke-dashoffset" from="{snake_len}" to="{-(length)}" dur="{DUR}s" repeatCount="indefinite"/>
</path>
<circle r="5.2" fill="{t["snake_a"]}" filter="url(#glow)">
<animateMotion dur="{DUR}s" repeatCount="indefinite" path="{d}"/>
</circle>
<circle r="2.1" fill="#ffffff">
<animateMotion dur="{DUR}s" repeatCount="indefinite" path="{d}"/>
</circle>
</svg>
'''


def main():
    demo = "--demo" in sys.argv
    try:
        levels = demo_levels() if demo else fetch_levels()
    except Exception as e:  # never fail the workflow over the calendar
        print(f"fetch failed ({e}); rendering empty grid", file=sys.stderr)
        levels = []
    os.makedirs("dist", exist_ok=True)
    with open("dist/github-contribution-grid-snake.svg", "w") as f:
        f.write(render("light", levels))
    with open("dist/github-contribution-grid-snake-dark.svg", "w") as f:
        f.write(render("dark", levels))
    print(f"wrote dist SVGs ({len(levels)} cells, demo={demo})")


if __name__ == "__main__":
    main()
