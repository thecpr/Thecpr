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
DUR = 24  # seconds per loop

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
    found = re.findall(
        r'id="contribution-day-component-(\d+)-(\d+)"[^>]*data-level="(\d)"', html)
    if found:
        return [(int(col), int(row), int(level)) for row, col, level in found]
    cells = re.findall(r'data-date="(\d{4}-\d{2}-\d{2})"[^>]*data-level="(\d)"', html)
    if not cells:
        cells = [(d, l) for l, d in
                 re.findall(r'data-level="(\d)"[^>]*data-date="(\d{4}-\d{2}-\d{2})"', html)]
    cells.sort()
    out = []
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


def path_points(levels=None):
    """Random slither across the grid: constantly turning, never straight.

    The snake enters at the left, wanders up and down at random while
    drifting right, and exits at the right. x only ever increases, so
    the route can never cross itself, leave the grid, or break; y
    reflects off the top/bottom rows. Seeded by date: stable within a
    day, a fresh random route every day.
    """
    import datetime
    import random
    rng = random.Random(datetime.date.today().isoformat())
    targets = sorted({(c, r) for c, r, l in (levels or []) if l > 0})
    c, r = 0, rng.randrange(ROWS)
    cells = [(c, r)]
    vertical_run = 0
    vertical_dir = rng.choice([-1, 1])
    while c < COLS - 1:
        nxt = next(((tc, tr) for tc, tr in targets if tc >= c and (tc, tr) not in cells), None)
        if nxt and c == nxt[0] and r != nxt[1]:
            # align vertically onto the contribution cell to eat it
            r += 1 if nxt[1] > r else -1
            vertical_run += 1
        elif nxt and nxt[0] - c <= 3 and r != nxt[1] and rng.random() < 0.8:
            r += 1 if nxt[1] > r else -1
            vertical_run += 1
        elif rng.random() < 0.62 and vertical_run < 2:
            if vertical_run == 0:
                vertical_dir = rng.choice([-1, 1])
            if r + vertical_dir < 0 or r + vertical_dir >= ROWS:
                c += 1
                vertical_run = 0
            else:
                r += vertical_dir
                vertical_run += 1
        else:
            c += 1
            vertical_run = 0
        cells.append((c, r))
    return cells


def smooth_path(pts):
    """Plain polyline through cell centers.

    No curve smoothing: like a real snake game, the body turns
    cleanly at grid points with rounded joins (stroke-linejoin),
    never looping or rotating around a point.
    """
    d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for x, y in pts[1:]:
        d += f" L {x:.1f} {y:.1f}"
    return d


def order_index(c, r):
    """Position of a cell along the serpentine path (0..COLS*ROWS-1)."""
    base = r * COLS
    return base + (c if r % 2 == 0 else COLS - 1 - c)


def render(theme_name, levels):
    t = THEMES[theme_name]
    level_map = {(c, r): l for c, r, l in levels}
    path_cells = path_points(levels)
    path_len = (len(path_cells) - 1) * STEP
    eat_at = {}
    for i, cell in enumerate(path_cells):
        if level_map.get(cell, 0) > 0 and cell not in eat_at:
            eat_at[cell] = DUR * (i * STEP) / (path_len + 120)
    rects = []
    for c in range(COLS):
        for r in range(ROWS):
            lvl = level_map.get((c, r), 0)
            x, y = PAD + c * STEP, PAD + r * STEP
            fill = t["levels"][min(lvl, 4)]
            if lvl > 0 and (c, r) in eat_at:
                t_eat = eat_at[(c, r)]
                cx, cy = center(c, r)
                k1 = max(t_eat / DUR, 0.001)
                k2 = min((t_eat + 0.45) / DUR, 0.999)
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" fill="{fill}">'
                    f'<animate attributeName="opacity" values="1;1;0.15;0.15;1" '
                    f'keyTimes="0;{k1:.4f};{k2:.4f};0.985;1" dur="{DUR}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="fill" values="{fill};{fill};#e9d5ff;{fill};{fill}" '
                    f'keyTimes="0;{k1:.4f};{min(k1+0.01,0.999):.4f};{k2:.4f};1" dur="{DUR}s" repeatCount="indefinite"/></rect>'
                    f'<circle cx="{cx}" cy="{cy}" r="6" fill="none" stroke="{t["snake_a"]}" stroke-width="2" opacity="0">'
                    f'<animate attributeName="r" values="6;6;22;22" keyTimes="0;{k1:.4f};{k2:.4f};1" dur="{DUR}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="0;0;0.85;0;0" keyTimes="0;{k1:.4f};{min(k1+0.012,0.999):.4f};{k2:.4f};1" dur="{DUR}s" repeatCount="indefinite"/></circle>'
                )
            else:
                rects.append(
                    f'<rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="3" '
                    f'fill="{fill}" opacity="0.65"/>'
                )
    d = smooth_path([center(c, r) for c, r in path_cells])
    # Approx path length: serpentine across 53 cols, 7 rows.
    length = (len(path_cells) - 1) * STEP
    snake_len = 120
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
<path d="{d}" fill="none" stroke="url(#snake)" stroke-width="10" stroke-linecap="round" stroke-linejoin="round" stroke-dasharray="{snake_len} {length}">
<animate attributeName="stroke-dashoffset" from="{snake_len}" to="{-(length)}" dur="{DUR}s" repeatCount="indefinite"/>
</path>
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
