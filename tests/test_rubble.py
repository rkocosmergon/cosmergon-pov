# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the kinds `rubble` (`r`) and `tower_down` (`u`), a wall and a tower blown up: low floors one sees over and walks
over, their faces (assets/surfaces/, tools/make_surfaces.py, lump POVRUB of tools/make_theme.py) and of the things `bomb`,
`mega_bomb` and `mine` (COSMERGON.md, "Rubble", "Deployables").

    python3 -m unittest tests.test_rubble

Standard library only; starts the headless binary like tests.test_ring. POV_OLD_BIN (optional): a build of the state before
the kinds; a picture without them must equal its picture byte for byte.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import figures  # noqa: E402
import make_map  # noqa: E402
import make_theme  # noqa: E402
import pov_measures  # noqa: E402
import theme_art as art  # noqa: E402
from tests import test_control as tc  # noqa: E402

OLD_BIN = os.environ.get("POV_OLD_BIN")
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
THEME = os.path.join(WORK.name, "wueste.wad")
SOURCE = os.path.join(ROOT, "doomgeneric", "pov_control.c")
LUMPS = None


def setUpModule():
    global LUMPS
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    LUMPS = make_theme.build_theme("wueste")
    with open(THEME, "wb") as handle:
        handle.write(make_theme.wad_bytes(LUMPS))


def tearDownModule():
    WORK.cleanup()


def render(lines, theme=THEME, binary=None, size="672x324", rise=0):
    """The last frame of a run (blocking mode: a frame is a step) as bytes (the PPM file); `rise` the -pov-rise in ms."""
    cmd = tc.command(MAP) if binary is None else [binary, "-iwad", tc.IWAD, "-file", MAP, "-pov-control"]
    cmd += ["-warp", "1", "1", "-pov-size", size, "-pov-rise", str(rise)]
    if theme:
        cmd += ["-pov-theme", theme]
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run(cmd, input=lines.encode("ascii"), env=tc.engine_env(out), stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, timeout=60)
        err = proc.stderr.decode("ascii", "replace")
        assert proc.returncode == 0, err
        assert "rejected=0" in err, err
        return bytes(tc.read_frames(out)[-1])


def wall(kind="wall", gap=()):
    """A wall along the column 26, y 20..28, from the default camera (24.5, 24.5, east); the cells of `gap` are `kind` instead."""
    return "".join("cell 26 %d %s\n" % (y, kind if y in gap else "wall") for y in range(20, 29))


MARAUDER = "thing 1 marauder 28.5 24.5 180\n"


class Breach(unittest.TestCase):
    def test_a_thing_behind_a_breach_is_seen_behind_a_whole_wall_it_is_not(self):
        whole = render(wall() + "next\n")
        self.assertEqual(render(wall() + MARAUDER + "next\n"), whole, "the wall hides the marauder")
        breach = render(wall("rubble", (24, 25)) + MARAUDER + "next\n")
        self.assertNotEqual(breach, render(wall("rubble", (24, 25)) + "next\n"), "through the breach the marauder shows")

    def test_the_same_with_the_row_characters(self):
        row = "row 24 " + "." * 26 + "r" + "." * 21 + "\n"
        by_cells = render("cell 26 24 rubble\ncell 26 20 tower_down\nnext\n")
        by_rows = render(row + "row 20 " + "." * 26 + "u" + "." * 21 + "\nnext\n")
        self.assertEqual(by_cells, by_rows)

    def test_the_stump_is_seen_over_a_tower_is_not(self):
        base = render(wall("tower", (24, 25)) + "next\n")
        self.assertEqual(render(wall("tower", (24, 25)) + MARAUDER + "next\n"), base, "a tower hides it")
        base = render(wall("tower_down", (24, 25)) + "next\n")
        self.assertNotEqual(render(wall("tower_down", (24, 25)) + MARAUDER + "next\n"), base)

    def test_rubble_is_neither_open_ground_nor_a_whole_wall_and_the_stump_is_no_tower(self):
        pictures = {k: render("cell 26 24 %s\nnext\n" % k) for k in ("empty", "rubble", "wall", "tower_down", "tower")}
        self.assertEqual(len(set(pictures.values())), len(pictures))
        for theme in (None, THEME):
            few = {k: render("cell 26 24 %s\nnext\n" % k, theme=theme) for k in ("empty", "rubble", "wall")}
            self.assertEqual(len(set(few.values())), 3, theme)

    def test_the_heap_is_lower_than_the_wall_whatever_the_theme(self):
        for theme in (None, THEME):
            # the same cell: the lower it is, the less of the picture it covers above the horizon
            def covered(kind):
                frame = render("cell 26 24 %s\nnext\n" % kind, theme=theme)
                base = render("next\n", theme=theme)
                w, _h = 672, 324
                head = len(frame) - 3 * w * 324
                rows = [y for y in range(324) if frame[head + 3 * y * w:head + 3 * (y + 1) * w]
                        != base[head + 3 * y * w:head + 3 * (y + 1) * w]]
                return rows[0]
            self.assertGreater(covered("rubble"), covered("wall"), theme)
            self.assertGreater(covered("tower_down"), covered("tower"), theme)

    def test_two_looks_of_rubble_occur(self):
        # the whole window rubble: the lower half of the picture is floor of that kind only; the world position
        # (`origin`) changes the choice of the looks, nothing else
        strips = set()
        rows = "".join("row %d %s\n" % (y, "r" * 48) for y in range(48))
        for x in range(0, 12):
            frame = render("origin %d 0\n" % x + rows + "next\n")
            head = len(frame) - 3 * 672 * 324
            strips.add(frame[head + 3 * 672 * 170:])
        self.assertGreaterEqual(len(strips), 2)

    def test_the_eye_stays_over_the_floor_it_stands_on(self):
        # in a field of rubble the camera is H_RUBBLE higher than on open ground: the picture of a wall of the same distance differs
        a = render(wall() + "next\n")
        b = render("".join("cell %d 24 rubble\n" % x for x in range(22, 26)) + wall() + "next\n")
        self.assertNotEqual(a, b)


def height_of(frame, base):
    """Rows of the picture that differ between two frames of one size, from the first to the last."""
    head = len(frame) - 3 * 672 * 324
    rows = [y for y in range(324) if frame[head + 3 * y * 672:head + 3 * (y + 1) * 672]
            != base[head + 3 * y * 672:head + 3 * (y + 1) * 672]]
    return rows[-1] - rows[0]


class Deployables(unittest.TestCase):
    def test_with_a_theme_each_has_its_own_picture(self):
        base = render("next\n")
        frames = {k: render("thing 1 %s 27.5 24.5 180\nnext\n" % k) for k in ("bomb", "mega_bomb", "mine")}
        self.assertEqual(len(set(frames.values())), 3)
        small = render("thing 1 marauder 27.5 24.5 180\nnext\n")
        for kind, frame in frames.items():
            self.assertNotEqual(frame, base, kind)
            self.assertLess(height_of(frame, base), height_of(small, base), "%s is lower than a marauder" % kind)

    def test_the_figures_are_templates_of_the_theme_layout(self):
        for kind in ("bomb", "mega_bomb", "mine"):
            grid, left, top = figures.read_template(os.path.join(figures.FIGURES_DIR, figures.template_name(kind, 0)))
            self.assertLess(max(v for line in grid for v in line if v is not None), 127, kind)
            self.assertLessEqual(len(grid), 40, "twice true size, about as large as the loot")
            self.assertGreaterEqual(len(grid[0]), 24, "not a speck at a few cells")


class Unchanged(unittest.TestCase):
    SCENE = ("cell 26 24 wall\ncell 27 24 tower\ncell 26 22 cell\ncell 28 26 own\nthing 1 marauder 25.5 24.5 180\n"
             "thing 2 monster 27.5 22.5 90\nnext\ncam 20 20 45\nnext\n")

    def test_a_program_that_does_not_send_them_gets_the_old_picture(self):
        # without a theme and with one: the same bytes as the build before
        if not OLD_BIN or not os.path.exists(OLD_BIN):
            self.skipTest("no build of the state before (POV_OLD_BIN)")
        for theme in (None, THEME):
            self.assertEqual(render(self.SCENE, theme=theme), render(self.SCENE, theme=theme, binary=OLD_BIN), theme)

    def test_the_old_build_rejects_the_new_characters(self):
        if not OLD_BIN or not os.path.exists(OLD_BIN):
            self.skipTest("no build of the state before (POV_OLD_BIN)")
        res = subprocess.run([OLD_BIN, "-iwad", tc.IWAD, "-file", MAP, "-pov-control"], input=b"cell 3 3 rubble\nnext\n",
                             env=tc.engine_env(WORK.name), capture_output=True, timeout=60)
        self.assertIn(b"rejected=1", res.stderr)


class Measures(unittest.TestCase):
    def test_the_height_is_the_same_in_the_program_and_in_the_tools_and_under_the_step(self):
        text = tc.read_text(SOURCE)
        got = int(re.search(r"#define POV_H_RUBBLE\s+(\d+)", text).group(1))
        self.assertEqual(got, pov_measures.H_RUBBLE)
        self.assertLess(got, 24, "under the engine's step: nothing stops a body")
        self.assertLess(got, pov_measures.EYE_HEIGHT // 2)

    def test_the_kinds_are_in_the_table_with_that_height(self):
        text = tc.read_text(SOURCE)
        for name in ("rubble", "tower_down"):
            self.assertRegex(text, r'\{ "%s",\s+"\w[\w-]*",\s+"\w+",\s+POV_H_RUBBLE,' % name)


class Faces(unittest.TestCase):
    def test_the_templates_hold_only_indices_of_the_layout(self):
        names = ("rubble_a-top", "rubble_a-side", "rubble_b-top", "rubble_b-side", "tower_down-top", "tower_down-side")
        for name in names:
            grid, _l, _t = figures.read_template(make_theme.surface_template(name))
            self.assertEqual(len(grid[0]), 256, name)
            self.assertEqual(len(grid), 256 if name.endswith("top") else 2 * pov_measures.H_RUBBLE, name)
            used = {v for line in grid for v in line}
            self.assertNotIn(None, used, name)
            self.assertLess(max(used), 127, name)

    def test_the_lump_and_the_faces_are_there_and_the_looks_differ(self):
        lumps = dict(LUMPS)
        self.assertEqual(len(lumps["POVRUB"]), 776)
        self.assertEqual(lumps["POVRUB"][:5], b"POVU\x01")
        flats = {name for name, _d in LUMPS}
        for name in ("LU00", "LU01", "LD00"):
            self.assertIn(name, flats)
            self.assertEqual(len(lumps[name]), 65536)
        self.assertNotEqual(lumps["LU00"], lumps["LU01"])
        surf = make_theme.surfaces()["tex"]
        self.assertNotEqual(surf["UX00"], surf["UX01"])
        self.assertNotEqual(surf["UX00"], surf["UY00"], "the faces x and y have their own tones")

    def test_a_side_is_drawn_in_its_role_and_the_ground(self):
        surf = make_theme.surfaces()["tex"]
        for name, role in (("UY00", "wall"), ("UY01", "wall"), ("DY00", "tower")):
            ids = art.I_ROLE[role]
            allowed = {ids["y0"], ids["y1"], art.I_GROUND_SHADE} | set(art.TW[ids["y0"]]) | set(art.TW[ids["y1"]])
            allowed |= set(art.TW[art.I_GROUND_SHADE])
            self.assertLessEqual({v for row in surf[name] for v in row}, allowed, name)


if __name__ == "__main__":
    unittest.main()
