#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""The surface templates (`assets/surfaces/`) from rendered pictures. Standard library only, deterministic.

    python3 tools/make_surfaces.py <picture-dir> [-o assets/surfaces]

Only needed to change the surfaces of the kinds `rubble` and `tower_down` and the edge of a hole; `tools/make_theme.py` builds a theme from the
templates alone.

<picture-dir> holds one folder per render (a template whose render is missing is left as it is) with `idle_dir0.png` (RGBA, transparent background, orthographic, 256 x 256 points):
  schutt_a-top, schutt_b-top, turm_stumpf-top   seen from above over one cell of 4 m: 64 points to the metre (2 to the unit)
  schutt_a-side, schutt_b-side, turm_stumpf-side  seen from the front over 128 units: 2 points to the unit, the ground at the
                                                  bottom (the 4 last rows are empty margin)
  lochrand_a-side, lochrand_b-side, lochrand_c-side  the three looks of the rim of a hole: a few low lumps with gaps, seen from the
                                                  front like a side (ground at the bottom, none higher than HOLE_RIM_ROWS points)
  bruchkante-side                                 the face of a broken floor over a cell edge, 32 units (1 m) high, seen from the front:
                                                  a thin crust in the colour of the ground on top, below two courses of stone
The renders are our own work, made as 3D models by a script in the Blender tool chain of the project (`COSMERGON.md`,
"Own figures"; "Surfaces of a blown up wall and tower"). The heap of rubble is broken wall (role `wall`), the stump is the
tower (role `tower`). The whole wall `mauer-*` is not used: the intact wall has its drawn faces already (`theme_art.py`).

A template is a 8 bit paletted PNG of palette INDICES of the theme layout, like a figure's (`figures.py`; value v + 1 is the
index v, no transparency is used). A top is 256 x 256 (a flat: 2 points to the unit); a side holds the lowest POV_H_RUBBLE
units only (256 x 2 * H_RUBBLE points; a wall of that height shows nothing above), its first row is the top edge of the wall.
The side is drawn in the faces `y`; the theme makes the faces `x` of it (`make_theme.py`). Each point goes to the nearest of
the source colours; the navy line becomes the line index of the surface it lies on (the "wide" twin, the stroke is 5 points);
where nothing is rendered the ground shows (the flat's ground, the wall's shaded ground).

Two templates differ (`hole_rim_{a,b,c}-side`, `hole_break-side`, the hole's edge, `COSMERGON.md` "Holes and the levels below"):
- The rim becomes a *masked* texture (the engine draws it as the gate of a door), so where nothing is rendered the point is
  TRANSPARENT in the template (value 0 of the PNG, no palette entry, as in a figure: a gap you see through), not ground. It holds the
  lowest HOLE_RIM_ROWS rows of the render (2 points to the unit, the ground at the bottom); the theme makes a texture of the
  rows the lumps reach (`make_theme.py`).
- The face of the break (HOLE_BREAK_ROWS rows from the first row of the render's outline: 32 units) has the crust in the shaded ground and the
  stone in the faces of the role `wall`; a block that was broken out (nothing rendered) is the darkest tone of the face (`y1`), a shadow in
  the stone, not ground: the ground shows only in the crust. The edge of the render under the last course is the same shadow.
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
HOLE_RIM_ROWS = 32          # the rim's templates: the lowest rows of the render (the lumps are 15 units high at the most)
HOLE_BREAK_TOP = 183        # the break's first row in the render (the top of the outline of the crust)
HOLE_BREAK_ROWS = 64        # 32 units, 2 points to the unit

# template name -> (render folder, source colour -> face key of the role, role, top or side)
WALL_SRC = {(108, 106, 119): 0, (82, 80, 93): 1, (78, 78, 90): 1}
TOWER_SRC = {(93, 93, 104): 0, (108, 108, 120): 1}
CRUST = 2                   # a source colour of the table that is the ground (the crust of the break), not a face of the role
BREAK_SRC = dict(WALL_SRC)
BREAK_SRC.update({(142, 131, 117): CRUST, (143, 132, 117): CRUST, (142, 132, 117): CRUST, (126, 122, 119): CRUST})
TEMPLATES = {
    "rubble_a-top": ("schutt_a-top", WALL_SRC, "wall", "t"),
    "rubble_a-side": ("schutt_a-side", WALL_SRC, "wall", "y"),
    "rubble_b-top": ("schutt_b-top", WALL_SRC, "wall", "t"),
    "rubble_b-side": ("schutt_b-side", WALL_SRC, "wall", "y"),
    "tower_down-top": ("turm_stumpf-top", TOWER_SRC, "tower", "t"),
    "tower_down-side": ("turm_stumpf-side", TOWER_SRC, "tower", "y"),
}
# the hole's edge: template -> (render folder, source table, rows of the render, what a point with nothing rendered becomes)
EDGE_TEMPLATES = {
    "hole_rim_a-side": ("lochrand_a-side", WALL_SRC, slice(BOTTOM - HOLE_RIM_ROWS, BOTTOM), "none"),
    "hole_rim_b-side": ("lochrand_b-side", WALL_SRC, slice(BOTTOM - HOLE_RIM_ROWS, BOTTOM), "none"),
    "hole_rim_c-side": ("lochrand_c-side", WALL_SRC, slice(BOTTOM - HOLE_RIM_ROWS, BOTTOM), "none"),
    "hole_break-side": ("bruchkante-side", BREAK_SRC, slice(HOLE_BREAK_TOP, HOLE_BREAK_TOP + HOLE_BREAK_ROWS), "shadow"),
}


def template_path(name: str, directory: str | None = None) -> str:
    return os.path.join(directory or SURFACES_DIR, name + ".png")


def dist(a, b) -> int:
    return sum((a[i] - b[i]) ** 2 for i in range(3))


def reduce_picture(width: int, height: int, rgba: bytes, table: dict, role: str, face: str, rows: slice, clear: str = "ground"):
    """A render as a grid of palette indices: the rows `rows`, every point on its own. `clear`: what a point with nothing
    rendered becomes: "ground", "none" (None: transparent in the template) or "shadow" (the darkest tone of the face)."""
    ids = art.I_ROLE[role]
    keys = (ids[face + "0"], ids[face + "1"])
    ground = art.I_GROUND if face == "t" else art.I_GROUND_SHADE
    keys3 = keys + (ground,)
    empty = {"ground": ground, "none": None, "shadow": keys[1]}[clear]
    LINE = -1
    grid = []
    for y in range(rows.start, rows.stop):
        line = []
        for x in range(width):
            r, g, b, a = rgba[(y * width + x) * 4:(y * width + x) * 4 + 4]
            if a < 128:
                line.append(empty)
            elif dist((r, g, b), LINE_SRC) <= LINE_TOL ** 2:
                line.append(LINE)
            else:
                best = min(table, key=lambda src: dist((r, g, b), src))
                line.append(keys3[table[best]])
        grid.append(line)
    # a line point is the line of the surface next to it (the most common one; the ground where nothing else is)
    plain = [list(line) for line in grid]
    for y, line in enumerate(grid):
        for x, v in enumerate(line):
            if v != LINE:
                continue
            near = Counter(plain[yy][xx] for yy in range(max(0, y - 2), min(len(grid), y + 3))
                           for xx in range(max(0, x - 2), min(width, x + 3))
                           if plain[yy][xx] != LINE and plain[yy][xx] is not None)
            base = near.most_common(1)[0][0] if near else keys[1] if clear == "none" else ground
            line[x] = art.TW[base][art.KIND["w"]]
    return grid


def make_templates(picture_dir: str, out_dir: str) -> list[str]:
    palette = make_theme.build_palette(dict(make_theme.THEMES["wueste"]))
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for name, (folder, table, role, face) in TEMPLATES.items():
        if not os.path.exists(os.path.join(picture_dir, folder, "idle_dir0.png")):
            print("no render %s: %s stays as it is" % (folder, name), file=sys.stderr)
            continue
        width, height, rgba = figures.read_png(os.path.join(picture_dir, folder, "idle_dir0.png"))
        assert width == 256 and height == 256, (folder, width, height)
        side = name.endswith("-side")
        rows = slice(BOTTOM - SIDE_ROWS, BOTTOM) if side else slice(0, height)
        grid = reduce_picture(width, height, rgba, table, role, face, rows)
        figures.write_template(template_path(name, out_dir), grid, 0, 0, palette)
        written.append(template_path(name, out_dir))
    for name, (folder, table, rows, clear) in EDGE_TEMPLATES.items():
        if not os.path.exists(os.path.join(picture_dir, folder, "idle_dir0.png")):
            print("no render %s: %s stays as it is" % (folder, name), file=sys.stderr)
            continue
        width, height, rgba = figures.read_png(os.path.join(picture_dir, folder, "idle_dir0.png"))
        assert width == 256 and height == 256, (folder, width, height)
        grid = reduce_picture(width, height, rgba, table, "wall", "y", rows, clear)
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
