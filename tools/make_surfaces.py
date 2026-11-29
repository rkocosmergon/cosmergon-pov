#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""The surface templates (`assets/surfaces/`) from rendered pictures. Standard library only, deterministic.

    python3 tools/make_surfaces.py <picture-dir> [-o assets/surfaces]

Only needed to change the surfaces of the kinds `rubble` and `tower_down`; `tools/make_theme.py` builds a theme from the
templates alone.

<picture-dir> holds one folder per render with `idle_dir0.png` (RGBA, transparent background, orthographic, 256 x 256 points):
  schutt_a-top, schutt_b-top, turm_stumpf-top   seen from above over one cell of 4 m: 64 points to the metre (2 to the unit)
  schutt_a-side, schutt_b-side, turm_stumpf-side  seen from the front over 128 units: 2 points to the unit, the ground at the
                                                  bottom (the 4 last rows are empty margin)
The renders are our own work, made as 3D models by a script in the Blender tool chain of the project (`COSMERGON.md`,
"Own figures"; "Surfaces of a blown up wall and tower"). The heap of rubble is broken wall (role `wall`), the stump is the
tower (role `tower`). The whole wall `mauer-*` is not used: the intact wall has its drawn faces already (`theme_art.py`).

A template is a 8 bit paletted PNG of palette INDICES of the theme layout, like a figure's (`figures.py`; value v + 1 is the
index v, no transparency is used). A top is 256 x 256 (a flat: 2 points to the unit); a side holds the lowest POV_H_RUBBLE
units only (256 x 2 * H_RUBBLE points; a wall of that height shows nothing above), its first row is the top edge of the wall.
The side is drawn in the faces `y`; the theme makes the faces `x` of it (`make_theme.py`). Each point goes to the nearest of
the source colours; the navy line becomes the line index of the surface it lies on (the "wide" twin, the stroke is 5 points);
where nothing is rendered the ground shows (the flat's ground, the wall's shaded ground).
"""

from __future__ import annotations

import argparse
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import figures  # noqa: E402
import make_theme  # noqa: E402
import pov_measures  # noqa: E402
import theme_art as art  # noqa: E402

SURFACES_DIR = make_theme.SURFACES_DIR
LINE_SRC = (90, 103, 122)   # the outline colour as rendered
LINE_TOL = 18
BOTTOM = 252                # the row of the ground in a side render: the last 4 rows are margin
SIDE_ROWS = 2 * pov_measures.H_RUBBLE

# template name -> (render folder, source colour -> face key of the role, role, top or side)
WALL_SRC = {(108, 106, 119): 0, (82, 80, 93): 1, (78, 78, 90): 1}
TOWER_SRC = {(93, 93, 104): 0, (108, 108, 120): 1}
TEMPLATES = {
    "rubble_a-top": ("schutt_a-top", WALL_SRC, "wall", "t"),
    "rubble_a-side": ("schutt_a-side", WALL_SRC, "wall", "y"),
    "rubble_b-top": ("schutt_b-top", WALL_SRC, "wall", "t"),
    "rubble_b-side": ("schutt_b-side", WALL_SRC, "wall", "y"),
    "tower_down-top": ("turm_stumpf-top", TOWER_SRC, "tower", "t"),
    "tower_down-side": ("turm_stumpf-side", TOWER_SRC, "tower", "y"),
}


def template_path(name: str, directory: str | None = None) -> str:
    return os.path.join(directory or SURFACES_DIR, name + ".png")


def dist(a, b) -> int:
    return sum((a[i] - b[i]) ** 2 for i in range(3))


def reduce_picture(width: int, height: int, rgba: bytes, table: dict, role: str, face: str, rows: slice):
    """A render as a grid of palette indices: the rows `rows`, every point on its own."""
    ids = art.I_ROLE[role]
    keys = (ids[face + "0"], ids[face + "1"])
    ground = art.I_GROUND if face == "t" else art.I_GROUND_SHADE
    LINE = -1
    grid = []
    for y in range(rows.start, rows.stop):
        line = []
        for x in range(width):
            r, g, b, a = rgba[(y * width + x) * 4:(y * width + x) * 4 + 4]
            if a < 128:
                line.append(ground)
            elif dist((r, g, b), LINE_SRC) <= LINE_TOL ** 2:
                line.append(LINE)
            else:
                best = min(table, key=lambda src: dist((r, g, b), src))
                line.append(keys[table[best]])
        grid.append(line)
    # a line point is the line of the surface next to it (the most common one; the ground where nothing else is)
    plain = [list(line) for line in grid]
    for y, line in enumerate(grid):
        for x, v in enumerate(line):
            if v != LINE:
                continue
            near = Counter(plain[yy][xx] for yy in range(max(0, y - 2), min(len(grid), y + 3))
                           for xx in range(max(0, x - 2), min(width, x + 3)) if plain[yy][xx] != LINE)
            base = near.most_common(1)[0][0] if near else ground
            line[x] = art.TW[base][art.KIND["w"]]
    return grid


def make_templates(picture_dir: str, out_dir: str) -> list[str]:
    palette = make_theme.build_palette(dict(make_theme.THEMES["wueste"]))
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for name, (folder, table, role, face) in TEMPLATES.items():
        width, height, rgba = figures.read_png(os.path.join(picture_dir, folder, "idle_dir0.png"))
        assert width == 256 and height == 256, (folder, width, height)
        side = name.endswith("-side")
        rows = slice(BOTTOM - SIDE_ROWS, BOTTOM) if side else slice(0, height)
        grid = reduce_picture(width, height, rgba, table, role, face, rows)
        figures.write_template(template_path(name, out_dir), grid, 0, 0, palette)
        written.append(template_path(name, out_dir))
    return written


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("pictures")
    ap.add_argument("-o", "--output", default=SURFACES_DIR)
    args = ap.parse_args()
    written = make_templates(args.pictures, args.output)
    print("wrote %d templates to %s" % (len(written), args.output))
    return 0


if __name__ == "__main__":
    sys.exit(main())
