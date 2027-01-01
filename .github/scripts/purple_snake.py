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
    """Random slither with clean, spaced turns; steers to eat dots.

    One target row per column, changing by at most one row per column
    and usually staying level for a few columns, so turns are spaced
    out and the body never folds or rotates on itself. Near a
    contribution cell the row eases toward it early, arriving aligned
    instead of lunging vertically at the last moment.
    Seeded by date: stable within a day, fresh route daily.
    """
    import datetime
    import random
    rng = random.Random(datetime.date.today().isoformat())
    all_targets = sorted({(c, r) for c, r, l in (levels or []) if l > 0})
    targets = []
    for tc, tr in all_targets:
        if not targets or tc - targets[-1][0] >= 4:
            targets.append((tc, tr))
    target_at = {}
    for tc, tr in targets:
        target_at.setdefault(tc, tr)
    rows = []
    r = rng.randrange(ROWS)
    for c in range(COLS):
        rows.append(r)
        nxt = next(((tc, tr) for tc, tr in targets if tc > c), None)
        if nxt and nxt[0] - c <= abs(nxt[1] - r) + 2:
            # ease toward the dot, one row per column, no lunge
            if r < nxt[1]:
                r += 1
            elif r > nxt[1]:
                r -= 1
        elif rng.random() < 0.38:
            r = max(0, min(ROWS - 1, r + rng.choice([-1, 1])))
    cells = []
    for c, r in enumerate(rows):
        if cells and cells[-1][1] != r:
            cells.append((c, cells[-1][1]))  # horizontal first
        cells.append((c, r))                  # then one vertical step
    # de-duplicate consecutive repeats
    out = []
    for cell in cells:
        if not out or out[-1] != cell:
            out.append(cell)
    return out


def smooth_path(pts):
    """Polyline with corner-cut turns (quadratic arc, radius half a cell).

    The body bends smoothly around grid points without overshooting,
    looping, or folding sharply on itself.
    """
    if len(pts) < 3:
        return "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts)
    rad = STEP / 2
    d = f"M {pts[0][0]:.1f} {pts[0][1]:.1f}"
    for i in range(1, len(pts) - 1):
        x0, y0 = pts[i - 1]; x1, y1 = pts[i]; x2, y2 = pts[i + 1]
        def toward(ax, ay, bx, by, dist):
            length = ((bx - ax) ** 2 + (by - ay) ** 2) ** 0.5 or 1
            return ax + (bx - ax) * dist / length, ay + (by - ay) * dist / length
        ax, ay = toward(x1, y1, x0, y0, rad)
        bx, by = toward(x1, y1, x2, y2, rad)
        d += f" L {ax:.1f} {ay:.1f} Q {x1:.1f} {y1:.1f} {bx:.1f} {by:.1f}"
    d += f" L {pts[-1][0]:.1f} {pts[-1][1]:.1f}"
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
            eat_at[cell] = DUR * max(i * STEP - 6, 0) / (path_len + 120)
    rects = []
    fx = []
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
                    f'keyTimes="0;{k1:.4f};{k2:.4f};0.985;1" dur="{DUR}s" repeatCount="indefinite"/></rect>'
                )
                fx.append(
                    f'<circle cx="{cx}" cy="{cy}" r="5" fill="#e9d5ff" opacity="0">'
                    f'<animate attributeName="r" values="5;5;13;13" keyTimes="0;{k1:.4f};{k2:.4f};1" dur="{DUR}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="0;0;0.9;0;0" keyTimes="0;{k1:.4f};{min(k1+0.01,0.999):.4f};{k2:.4f};1" dur="{DUR}s" repeatCount="indefinite"/></circle>'
                    f'<circle cx="{cx}" cy="{cy}" r="6" fill="none" stroke="{t["snake_a"]}" stroke-width="2.5" opacity="0">'
                    f'<animate attributeName="r" values="6;6;24;24" keyTimes="0;{k1:.4f};{k2:.4f};1" dur="{DUR}s" repeatCount="indefinite"/>'
                    f'<animate attributeName="opacity" values="0;0;0.95;0;0" keyTimes="0;{k1:.4f};{min(k1+0.01,0.999):.4f};{k2:.4f};1" dur="{DUR}s" repeatCount="indefinite"/></circle>'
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
{''.join(fx)}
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
