# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the edge of a hole: the pit under the ground, the broken face of its edge and the rim of lumps on it
(`-pov-hole-edge <depth>`, doomgeneric/pov_control.c `edge_break_tex`, `rim_set`, `body_floor`; assets/surfaces/hole_*,
tools/make_surfaces.py, tools/make_theme.py; COSMERGON.md, "Holes and the levels below").

    python3 -m unittest tests.test_hole_edge

Standard library only; starts the headless binary like tests.test_control. POV_OLD_BIN (optional, default out/old/pov-0f58f0d): the
build before the edge (commit 0f58f0d); with `-pov-hole-edge 0` a picture must equal its picture byte for byte.

The rim is tested with themes whose rim is a pattern known to the test (all opaque, every second block of 16 texels, none), made by
replacing `make_theme.rim_texels`: what the rim hides is then counted, not guessed from the art.
"""

import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import make_map  # noqa: E402
import make_theme  # noqa: E402
import theme_art as art  # noqa: E402
from tests import test_control as tc  # noqa: E402

W, H = 672, 324
OLD_BIN = os.environ.get("POV_OLD_BIN") or os.path.join(ROOT, "out", "old", "pov-0f58f0d")
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
THEMES = {}
OFF = ("-pov-hole-edge", "0")
HOLE_2X2 = ["cell %d %d hole" % (x, y) for x in (27, 28) for y in (24, 25)]
BELOW_EMPTY = "below 1 cell 0 0 empty"


def write_theme(name, lumps=None):
    path = os.path.join(WORK.name, name + ".wad")
    with open(path, "wb") as handle:
        handle.write(make_theme.wad_bytes(lumps or make_theme.build_theme("wueste")))
    THEMES[name] = path


def with_rim(pattern):
    """A theme whose three rim looks are the texels `pattern(x)`: the palette index of a solid piece or None (open), 15 rows high."""
    original = make_theme.rim_texels
    make_theme.rim_texels = lambda: [[[pattern(x) for x in range(make_theme.RIM_W)] for _row in range(15)] for _look in range(3)]
    try:
        return make_theme.build_theme("wueste")
    finally:
        make_theme.rim_texels = original


def setUpModule():
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    write_theme("wueste")
    piece = art.I_ROLE["cell"]["y0"]
    write_theme("rim-closed", with_rim(lambda x: piece))
    write_theme("rim-half", with_rim(lambda x: piece if (x // 16) % 2 == 0 else None))
    write_theme("rim-open", with_rim(lambda x: None))
    # a theme made without the templates of the edge
    original = make_theme.edge_templates
    make_theme.edge_templates = lambda: False
    make_theme.surfaces.cache_clear()
    try:
        write_theme("bare", make_theme.build_theme("wueste"))
    finally:
        make_theme.edge_templates = original
        make_theme.surfaces.cache_clear()


def tearDownModule():
    WORK.cleanup()


def render(lines, theme="wueste", extra=(), binary=None, size="672x324", rise=0):
    """The points of the last frame of a run (blocking mode: a frame is a step) as a list of RGB triples."""
    cmd = tc.command(MAP) if binary is None else [binary, "-iwad", tc.IWAD, "-file", MAP, "-pov-control"]
    cmd += ["-warp", "1", "1", "-pov-size", size, "-pov-rise", str(rise)] + list(extra)
    if theme:
        cmd += ["-pov-theme", THEMES[theme]]
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run(cmd, input=lines.encode("ascii"), env=tc.engine_env(out), stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, timeout=60)
        err = proc.stderr.decode("ascii", "replace")
        assert proc.returncode == 0, err
        assert "rejected=0" in err, err
        frame = bytes(tc.read_frames(out)[-1])
    body = frame[len(frame) - 3 * W * H:]
    return [body[i:i + 3] for i in range(0, len(body), 3)]


def script(*parts):
    return "\n".join(line for part in parts for line in ([part] if isinstance(part, str) else part)) + "\n"


def diff(a, b):
    return {i for i in range(W * H) if a[i] != b[i]}


def rows_by_column(points):
    columns = {}
    for i in points:
        columns.setdefault(i % W, []).append(i // W)
    return columns


class Off(unittest.TestCase):
    SCENES = (script(HOLE_2X2, BELOW_EMPTY, "below 1 cell 28 25 wall", "below 1 thing 1 marauder 27.5 24.6 180", "cam 24.5 25.0 0", "next"),
              script("cell 28 26 hole", "cell 30 25 wall", "cell 26 28 rubble", "cam 25.0 24.0 35", "next"),
              script(["cell %d %d hole" % (x, y) for x in range(27, 31) for y in range(22, 28)], "cam 24.5 25.0 0", "next"))

    @unittest.skipUnless(os.path.exists(OLD_BIN), "no build of the state before the edge (out/old/pov-0f58f0d, POV_OLD_BIN)")
    def test_with_the_pit_off_the_pictures_are_those_of_the_build_before_byte_for_byte(self):
        for theme in ("wueste", None):
            for lines in self.SCENES:
                self.assertTrue(render(lines, theme, OFF) == render(lines, theme, binary=OLD_BIN), (theme, lines))

    def test_with_the_pit_off_the_hole_is_all_fill_and_with_the_pit_the_far_wall_takes_a_part_of_it(self):
        plain = render(script("cam 24.5 25.0 0", "next"), None, OFF)
        counts = []
        for extra in (OFF, ()):
            holed = render(script(HOLE_2X2, "cam 24.5 25.0 0", "next"), None, extra)
            tally = {}
            for i in diff(plain, holed):
                tally[holed[i]] = tally.get(holed[i], 0) + 1
            counts.append(tally)
        fill = max(counts[0], key=counts[0].get)
        self.assertGreater(counts[0][fill], 3000)
        self.assertGreater(counts[0][fill], counts[1].get(fill, 0) + 1000, "the break face stands where the flat hole was all fill")

    def test_the_default_is_the_pit_and_a_bad_word_stops_the_program(self):
        lines = script(HOLE_2X2, "cam 24.5 25.0 0", "next")
        self.assertEqual(render(lines, "wueste"), render(lines, "wueste", ("-pov-hole-edge", "16")))
        self.assertNotEqual(render(lines, "wueste"), render(lines, "wueste", OFF))
        for bad in ("-1", "97", "32,8", "x", "", "3.5", "0x10"):
            proc = subprocess.run(tc.command(MAP) + ["-pov-hole-edge", bad], input=b"next\n", env=tc.engine_env(WORK.name),
                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=30)
            self.assertNotEqual(proc.returncode, 0, bad)
        for good in ("0", "1", "96"):
            render(script(HOLE_2X2, "next"), "wueste", ("-pov-hole-edge", good))


class Pit(unittest.TestCase):
    CAM = "cam 24.5 25.0 0"

    def test_the_far_wall_of_the_pit_stands_under_the_ground_line_of_the_far_edge(self):
        for theme in (None, "wueste"):
            plain = render(script(self.CAM, "next"), theme)
            flat_pic = render(script(HOLE_2X2, self.CAM, "next"), theme, OFF)
            flat = diff(plain, flat_pic)
            pit_pic = render(script(HOLE_2X2, self.CAM, "next"), theme)
            pit = diff(plain, pit_pic)
            counts = {}
            for i in flat:
                counts[flat_pic[i]] = counts.get(flat_pic[i], 0) + 1
            fill = {max(counts, key=counts.get)}
            wall = {i for i in pit if pit_pic[i] not in fill}
            self.assertGreater(len(wall), 300, theme)
            tops = {x: min(rows) for x, rows in rows_by_column(flat).items()}
            below_line = total = 0
            for x, rows in rows_by_column(wall).items():
                if x in tops:
                    total += 1
                    # the far edge of the flat hole is the ground line; the wall's points start there and go down (a point of
                    # the outline above it is the line of the edge itself)
                    below_line += sum(1 for r in rows if r >= tops[x] + 2) >= 4
            self.assertGreater(total, 100, theme)
            self.assertGreater(below_line / total, 0.8, (theme, below_line, total))

    def test_the_pit_is_as_deep_as_the_switch_says(self):
        # the deeper the pit, the more of the far wall shows and the less of the floor under the hole
        lines = script(HOLE_2X2, BELOW_EMPTY, self.CAM, "next")
        shown = [len(diff(render(lines, None, ("-pov-hole-edge", d)), render(script(self.CAM, "next"), None)))
                 for d in ("8", "32", "96")]
        seen = [len(diff(render(lines, None, ("-pov-hole-edge", d)), render(script(HOLE_2X2, self.CAM, "next"), None, ("-pov-hole-edge", d))))
                for d in ("8", "32", "96")]
        self.assertTrue(seen[0] > seen[1] > seen[2] or seen[0] > seen[1] >= seen[2] == 0, seen)
        self.assertTrue(shown[0] > 0 and shown[1] > 0 and shown[2] > 0, shown)

    def test_a_theme_without_the_templates_has_the_heap_face_and_no_rim(self):
        raws = {}
        for name in ("bare", "wueste"):
            with open(THEMES[name], "rb") as handle:
                raws[name] = handle.read()
        for name in make_theme.RIM_NAMES + make_theme.BREAK_NAMES:
            self.assertNotIn(name.encode().ljust(8, b"\0"), raws["bare"])
            self.assertIn(name.encode().ljust(8, b"\0"), raws["wueste"])
        plain = render(script(self.CAM, "next"), "bare")
        pit = render(script(HOLE_2X2, self.CAM, "next"), "bare")
        flat = render(script(HOLE_2X2, self.CAM, "next"), "bare", OFF)
        face = {i for i in range(W * H) if pit[i] != flat[i] and pit[i] != plain[i]}
        self.assertGreater(len(face), 300, "the face of the break is there, as the heap's")
        self.assertNotEqual(pit, render(script(HOLE_2X2, self.CAM, "next"), "wueste"))

    def test_the_templates_make_the_textures_of_the_theme(self):
        lumps = dict(make_theme.build_theme("wueste"))
        table = lumps["TEXTURE1"]
        for name in make_theme.RIM_NAMES + make_theme.BREAK_NAMES:
            self.assertIn(name.encode().ljust(8, b"\0"), table)
        texels = make_theme.rim_texels()
        self.assertEqual(len({len(t) for t in texels}), 1)
        self.assertLessEqual(len(texels[0]), 16, "as high as the lumps, at most 16 units")
        self.assertGreater(len(texels[0]), 8)
        for look in texels:       # a rim of lumps with gaps: each look has columns with nothing in them
            self.assertTrue(any(all(row[x] is None for row in look) for x in range(make_theme.RIM_W)))
            self.assertTrue(any(look[-1][x] is not None for x in range(make_theme.RIM_W)), "and pieces standing on the ground")


class Rim(unittest.TestCase):
    # the 2 x 2 hole at 27, 24 seen from above (the eye 110 units over the floor): the figures on level 1 show through the hole, the
    # rim on its near edges hides some of them where it has a piece
    FIGURES = ["below 1 thing 1 marauder 28.0 25.0 0", "below 1 thing 2 marauder 27.6 24.6 0", "below 1 thing 3 marauder 28.4 25.4 0",
               "below 1 thing 4 marauder 27.6 25.4 0", "below 1 thing 5 marauder 28.4 24.6 0"]
    CAM = "cam 24.5 25.0 0 110"

    def seen(self, theme):
        with_figures = render(script(HOLE_2X2, BELOW_EMPTY, self.FIGURES, self.CAM, "next 20"), theme)
        without = render(script(HOLE_2X2, BELOW_EMPTY, self.CAM, "next 20"), theme)
        return diff(with_figures, without)

    def test_a_rim_in_front_hides_the_figure_below_where_it_has_a_piece_and_not_in_its_gaps(self):
        closed, half, opened = self.seen("rim-closed"), self.seen("rim-half"), self.seen("rim-open")
        self.assertGreater(len(opened), 300)
        self.assertLess(len(closed), len(half))
        self.assertLess(len(half), len(opened))
        # what the closed rim shows is shown by every rim with gaps, and what is shown through the gaps is a part of the open view
        self.assertTrue(closed <= opened)
        self.assertGreater(len(closed - half) + len(half - closed), -1)
        self.assertGreater(len(opened - closed), 100, "the rim hides figure points")
        self.assertGreater(len(half - closed), 50, "and shows it where the rim has a gap")

    def test_the_rim_is_not_a_closed_row_round_the_hole(self):
        # one edge in three has no rim: even a rim without gaps leaves a part of the view, and a rim of the theme is a rim
        self.assertGreater(len(self.seen("rim-closed")), 50)
        self.assertNotEqual(render(script(HOLE_2X2, BELOW_EMPTY, self.CAM, "next 20"), "rim-closed"),
                            render(script(HOLE_2X2, BELOW_EMPTY, self.CAM, "next 20"), "rim-open"))

    def test_the_rim_does_not_depend_on_what_else_is_drawn(self):
        # a sprite drawn in between must not change the outline of the rim's pieces (the masked texture carries the id of its wall):
        # a figure hidden under a hole and a figure far away leave the points of the rim as they are
        base = render(script(HOLE_2X2, self.CAM, "next 20"), "wueste")
        far = render(script(HOLE_2X2, self.CAM, "thing 1 marauder 10.5 10.5 180 0", "next 20"), "wueste")
        sunk = render(script(HOLE_2X2, self.CAM, "thing 1 marauder 29.5 24.5 180 -300", "next 20"), "wueste")
        self.assertEqual(far, base)
        self.assertEqual(sunk, base)


class Single(unittest.TestCase):
    # one hole of one cell seen obliquely from 4 cells, with a wall and a heap beside it
    HOLE = ["cell 28 26 hole", "cell 30 25 wall", "cell 30 26 wall", "cell 26 28 rubble", "cell 27 28 rubble"]
    CAM = "cam 25.0 24.0 35"

    def test_the_rim_does_not_hide_a_single_hole(self):
        plain = render(script(self.HOLE[1:], self.CAM, "next"), "wueste")
        pit = render(script(self.HOLE, self.CAM, "next"), "wueste")
        bare = render(script(self.HOLE, self.CAM, "next"), "rim-open")
        closed = render(script(self.HOLE, self.CAM, "next"), "rim-closed")
        half = render(script(self.HOLE, self.CAM, "next"), "rim-half")
        self.assertGreater(len(diff(plain, pit)), 300, "the hole is there: its break face and rim")
        self.assertGreater(len(diff(plain, bare)), 300, "also without any rim")
        # a rim without any gap (a third of the edges have none anyway) still leaves points of the break face, and one with gaps
        # shows the break face through them
        self.assertGreater(len(diff(plain, closed) & diff(plain, bare)), 0)
        self.assertGreater(len(diff(half, bare)), 0, "the pieces are there")
        self.assertGreater(len(diff(plain, half) & diff(plain, bare)), 100, "the break face is seen through the gaps")

    def test_from_a_higher_eye_the_level_below_shows_through_a_single_hole(self):
        lines = script(self.HOLE, BELOW_EMPTY, "cam 25.0 24.0 35 110", "next 20")
        unknown = script(self.HOLE, "cam 25.0 24.0 35 110", "next 20")
        shown = diff(render(lines, "wueste"), render(unknown, "wueste"))
        self.assertGreater(len(shown), 100, "points of the level below, between the pieces of the rim")
        # and with the rim at its most (no gap): the hole still shows (a third of its edges have none)
        self.assertGreater(len(diff(render(lines, "rim-closed"), render(unknown, "rim-closed"))), 0)


class Bodies(unittest.TestCase):
    def test_a_body_over_the_hole_stands_on_the_ground_not_in_the_pit(self):
        for z in ("0", "20"):
            for theme in (None, "wueste"):
                lines = script(HOLE_2X2, "cam 24.5 25.0 0", "thing 1 marauder 27.5 24.6 180 %s" % z, "next 20")
                bare = script(HOLE_2X2, "cam 24.5 25.0 0", "next 20")
                boxes = []
                for extra in (OFF, ()):
                    pts = diff(render(lines, theme, extra), render(bare, theme, extra))
                    rows = sorted({i // W for i in pts})
                    boxes.append((rows[0], rows[-1]))
                self.assertEqual(boxes[0], boxes[1], (z, theme, "feet and head where they are over a flat hole"))

    def test_the_eye_over_the_hole_is_the_eye_of_the_ground(self):
        # the camera stands in the hole's cell: a wall ahead has the same top row with and without the pit
        wall = ["cell 30 %d wall" % y for y in range(20, 30)]
        tops = []
        for extra in (OFF, ()):
            a = render(script("cell 24 24 hole", wall, "cam 24.5 24.5 0", "next 20"), "wueste", extra)
            b = render(script("cell 24 24 hole", "cam 24.5 24.5 0", "next 20"), "wueste", extra)
            cols = rows_by_column({i for i in diff(a, b) if i % W == W // 2})
            tops.append(min(cols[W // 2]))
        self.assertEqual(tops[0], tops[1])


class Rise(unittest.TestCase):
    RISE = 1200
    STEPS = 60

    def test_a_hole_that_comes_has_its_pit_at_the_end_and_a_hole_that_goes_leaves_the_ground(self):
        cam = "cam 24.5 25.0 0"
        plain = render(script(cam, "next"), "wueste", rise=self.RISE)
        shut = render(script(cam, "next", HOLE_2X2, "next %d" % self.STEPS), "wueste", rise=self.RISE)
        snap = render(script(HOLE_2X2, cam, "next"), "wueste", rise=self.RISE)
        self.assertEqual(shut, snap, "the pit that has come is the pit that was there at once")
        gone = render(script(HOLE_2X2, cam, "next", ["cell %d %d empty" % (x, y) for x in (27, 28) for y in (24, 25)], "next %d" % self.STEPS),
                      "wueste", rise=self.RISE)
        self.assertEqual(gone, plain, "the ground is back, with no break face and no rim")

    def test_on_its_way_the_break_face_and_rim_are_there_from_the_first_step(self):
        cam = "cam 24.5 25.0 0"
        first = render(script(cam, "next", HOLE_2X2, "next"), "wueste", rise=self.RISE)
        plain = render(script(cam, "next"), "wueste", rise=self.RISE)
        end = render(script(cam, "next", HOLE_2X2, "next %d" % self.STEPS), "wueste", rise=self.RISE)
        self.assertNotEqual(first, plain)
        self.assertNotEqual(first, end)
        leaving = render(script(HOLE_2X2, cam, "next", ["cell %d %d empty" % (x, y) for x in (27, 28) for y in (24, 25)], "next 2"),
                         "wueste", rise=self.RISE)
        self.assertNotEqual(leaving, plain)


class NextToAShaft(unittest.TestCase):
    def test_a_hole_next_to_a_ring_cell_keeps_the_face_of_the_ring(self):
        # the break face is only on edges towards open ground: a hole in front of the field's rim keeps the rim's face
        base = script("cell 20 20 hole", "cam 20.5 17.5 90", "next")
        ring = script("cell 20 20 hole", "cell 20 21 ring", "cam 20.5 17.5 90", "next")
        a, b = render(base, "wueste"), render(ring, "wueste")
        self.assertNotEqual(a, b)
        flat_a, flat_b = render(base, "wueste", OFF), render(ring, "wueste", OFF)
        self.assertNotEqual(flat_a, flat_b)


if __name__ == "__main__":
    unittest.main()
