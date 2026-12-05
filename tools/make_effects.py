#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""The pictures of the three effects of cos20 #923: the grey plague, the comet and the solar flare (COSMERGON.md, "Effects").
Standard library only, deterministic.

    python3 tools/make_effects.py <picture-dir> [-o assets/effects]

Only needed to change the pictures; `tools/make_theme.py` builds a theme from the templates alone. <picture-dir> holds the renders of
the graphics workshop (own work of the project, like the figures): `plague_floor-p0..2.png`, `plague_cell-p0..2.png` (256 x 256,
opaque), `comet-{head,fire_l,fire_s,smoke_hell_l,smoke_hell_s,smoke_dunkel_l,smoke_dunkel_s,flash}.png`, `sun-p0..2.png`,
`spark-0..2.png` (RGBA, transparent background). Every point is put on a colour of the theme layout (the roles, the navy line), so a
template is the same for every theme: value 0 transparent, value v + 1 is the index v (as the figures'). There is no grey in the
layout: the plague's grey coating is the tower's violet tones, the smoke too, the fire the wall's and the own colour's.
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures  # noqa: E402
import make_figures  # noqa: E402
import make_theme  # noqa: E402
import theme_art as art  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
EFFECTS_DIR = os.path.join(os.path.dirname(HERE), "assets", "effects")
SURFACES_DIR = os.path.join(os.path.dirname(HERE), "assets", "surfaces")

COMET_SCALE = 0.50      # sprite points per render point: the head is 200 units (6 m) high with its flame, 144 wide
SUN_POINTS = 128        # the sun disc, from 402 render points
SPARK_POINTS = 24       # a spark, from 36 render points
COMET_FRAMES = ("head", "fire_l", "fire_s", "smoke_hell_l", "smoke_hell_s", "smoke_dunkel_l", "smoke_dunkel_s", "flash")
SUN_SOURCE = (0, 0)     # unused marker

# source colour -> (role, key) or "navy"; the nearest source colour wins, the outline colour of the render wins within its tolerance
FIRE = {(206, 63, 25): ("wall", "t1"), (255, 129, 39): ("wall", "t0"), (255, 200, 80): ("own", "t1"), (255, 247, 218): ("own", "t0"),
        (48, 41, 42): "navy", (40, 40, 40): "navy", (135, 127, 128): ("tower", "t1"), (108, 101, 100): ("tower", "y0"),
        (56, 56, 56): ("tower", "y1")}
SUN = {(237, 123, 25): ("wall", "t0"), (255, 170, 39): ("own", "t1"), (255, 215, 80): ("own", "t0"), (255, 231, 118): ("own", "t0"),
       (255, 196, 63): ("own", "t1"), (255, 252, 229): ("own", "t0")}
# the plague: dark, mid and light of the coating, and the gold flecks; the wall faces use the y keys (x from them as for a heap)
PLAGUE_FLAT = {"dark": ("tower", "y1"), "mid": ("tower", "t1"), "light": ("tower", "t0"), "fleck": ("own", "t0")}
PLAGUE_WALL = {"dark": ("tower", "y1"), "mid": ("tower", "y0"), "light": ("tower", "t1"), "fleck": ("own", "t0")}


def plague_grid(path: str, table: dict):
    width, height, rgba = figures.read_png(path)
    grid = []
    for y in range(height):
        row = []
        for x in range(width):
            r, g, b, _a = rgba[(y * width + x) * 4:(y * width + x) * 4 + 4]
            if r - b > 40:
                key = "fleck"
            else:
                lum = (r + g + b) / 3
                key = "dark" if lum < 100 else "mid" if lum < 140 else "light"
            row.append(make_figures.target_index(table[key]))
        grid.append(row)
    return grid


def reduce_to(path: str, table: dict, scale: float):
    """A render as a grid of palette indices (None transparent) cut to its box, `scale` points per render point; origin = the centre."""
    width, height, rgba = figures.read_png(path)
    quant = make_figures.quantiser(table)
    xs = [x for y in range(height) for x in range(width) if rgba[(y * width + x) * 4 + 3] >= 128]
    ys = [y for y in range(height) for x in range(width) if rgba[(y * width + x) * 4 + 3] >= 128]
    x0, x1, y0, y1 = min(xs), max(xs) + 1, min(ys), max(ys) + 1
    w, h = max(1, round((x1 - x0) * scale)), max(1, round((y1 - y0) * scale))
    grid = []
    for oy in range(h):
        row = []
        for ox in range(w):
            sx0, sx1 = x0 + int(ox / scale), max(x0 + int((ox + 1) / scale), x0 + int(ox / scale) + 1)
            sy0, sy1 = y0 + int(oy / scale), max(y0 + int((oy + 1) / scale), y0 + int(oy / scale) + 1)
            seen: Counter = Counter()
            opaque = area = 0
            for sy in range(sy0, min(sy1, height)):
                for sx in range(sx0, min(sx1, width)):
                    area += 1
                    r, g, b, a = rgba[(sy * width + sx) * 4:(sy * width + sx) * 4 + 4]
                    if a >= 128:
                        opaque += 1
                        seen[quant((r, g, b))] += 1
            if area == 0 or opaque * 2 <= area:
                row.append(None)
                continue
            lines = seen.pop(art.I_OUTLINE, 0)
            row.append(art.I_OUTLINE if lines * 2 >= opaque or not seen else seen.most_common(1)[0][0])
        grid.append(row)
    return grid, w // 2, h // 2


def make(picture_dir: str, out_dir: str = EFFECTS_DIR) -> list[str]:
    palette = make_theme.build_palette(dict(make_theme.THEMES["wueste"]))
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for phase in range(3):
        for name, table in (("plague_floor", PLAGUE_FLAT), ("plague_cell", PLAGUE_WALL)):
            path = os.path.join(SURFACES_DIR, "%s-p%d.png" % (name, phase))
            figures.write_template(path, plague_grid(os.path.join(picture_dir, "%s-p%d.png" % (name, phase)), table), 0, 0, palette)
            written.append(path)
    for frame in COMET_FRAMES:
        grid, left, top = reduce_to(os.path.join(picture_dir, "comet-%s.png" % frame), FIRE if frame != "flash" else SUN, COMET_SCALE)
        path = os.path.join(out_dir, "comet-%s.png" % frame)
        figures.write_template(path, grid, left, top, palette)
        written.append(path)
    for phase in range(3):
        for name, points in (("sun-p%d" % phase, SUN_POINTS), ("spark-%d" % phase, SPARK_POINTS)):
            width, _h, _r = figures.read_png(os.path.join(picture_dir, name + ".png"))
            grid, left, top = reduce_to(os.path.join(picture_dir, name + ".png"), SUN, points / 402.0 if name.startswith("sun") else points / 36.0)
            path = os.path.join(out_dir, name + ".png")
            figures.write_template(path, grid, left, top, palette)
            written.append(path)
    return written


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pictures")
    ap.add_argument("-o", "--output", default=EFFECTS_DIR)
    args = ap.parse_args()
    print("wrote %d templates" % len(make(args.pictures, args.output)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
