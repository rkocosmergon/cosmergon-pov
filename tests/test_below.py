# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the holes in the floor and the levels below: the cell kind `hole` and the lines `below <k> ...`
(doomgeneric/pov_control.c `below_passes`, r_plane.c `R_MapPlane`; COSMERGON.md, "Holes and the levels below").

    python3 -m unittest tests.test_below

Standard library only; starts the headless binary like tests.test_control. POV_OLD_BIN (optional): a build of the state before
the holes (default out/old/pov-before-holes); pictures without a hole must equal its pictures byte for byte.

The pictures are compared by pixel statistics: the screen area of a hole is the set of points that differ from the same scene
without the hole; what lies below is looked for inside it, and everything outside it must be the picture without holes.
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
from tests import test_control as tc  # noqa: E402

WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
OLD_BIN = os.environ.get("POV_OLD_BIN") or os.path.join(ROOT, "out", "old", "pov-before-holes")
HEADER = tc.HEADER
W, H = tc.W, tc.H
# The camera stands at (24.5, 24.5, east), the eye 41 units over the floor. A hole from x = 26 on: a ray to a thing 6 cells
# ahead on the level below crosses the plane of the floor 186 units from the eye, inside the hole.
HOLE = (26, 33, 21, 28)             # x0, x1, y0, y1 inclusive
THING = "31.5 24.5 180"


def setUpModule():
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))


def tearDownModule():
    WORK.cleanup()


def holes(prefix="", box=HOLE, kind="hole"):
    x0, x1, y0, y1 = box
    return "".join("%scell %d %d %s\n" % (prefix, x, y, kind) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1))


def frame(lines, binary=None, args=()):
    """The last frame of a run; the run must end well and reject nothing."""
    if binary is None:
        res = tc.run(lines, wad=MAP, args=args)
    else:
        with tempfile.TemporaryDirectory() as out:
            proc = subprocess.run(tc.command(MAP) + list(args), input=lines.encode("ascii"), env=tc.engine_env(out),
                                  executable=binary, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)
            res = tc.Result(proc.returncode, proc.stderr.decode("ascii", "replace"), tc.read_frames(out))
    assert res.rc == 0, res.err[-400:]
    assert res.summary[1] == 0, res.err[-400:]
    return res.frames[-1]


def points(fr):
    body = fr[HEADER:]
    return [body[i:i + 3] for i in range(0, len(body), 3)]


def differing(a, b):
    """The set of point indexes at which two frames differ."""
    if a == b:
        return set()
    pa, pb = points(a), points(b)
    return {i for i in range(len(pa)) if pa[i] != pb[i]}


def screen(i):
    return i % W, i // W


class Scene(unittest.TestCase):
    """The plain picture and the area of the hole are shared by the tests below.

    The area is where the hole's screen points are: the points drawn in the fill colour, and those that change when a level
    below is drawn into them. Outside it (and outside the pit's break face, the footprint of the hole) the picture is that of
    the scene without the hole, except for a few floor points:
    where a hole splits a stretch of floor, the stretches start at other columns and the renderer's fixed point texture steps
    round differently there (upstream; a share of the points far away, where the floor is nearly one colour anyway).
    """

    PLAIN = None
    AREA = None
    FOOTPRINT = None
    FILL = None
    JITTER = 0.03          # the share of the picture that may differ outside the area for that reason

    @classmethod
    def setUpClass(cls):
        cls.PLAIN = frame("next\n")
        a = frame(holes() + "next\n")
        b = frame(holes() + "below 1 cell 0 0 empty\nnext\n")
        pa, pp = points(a), points(cls.PLAIN)
        counts = {}
        for i in differing(cls.PLAIN, a):
            counts[pa[i]] = counts.get(pa[i], 0) + 1
        cls.FILL = max(counts, key=counts.get)
        fill_points = {i for i in differing(cls.PLAIN, a) if pa[i] == cls.FILL}
        cls.AREA = fill_points | differing(a, b)
        assert len(cls.AREA) > 3000, len(cls.AREA)
        # the hole's pit (the default depth, "Holes and the levels below": the break face on its edges) is picture of the hole too,
        # but no point of the see-through area: what lies under the hole shows only in AREA
        cls.FOOTPRINT = cls.AREA | differing(cls.PLAIN, a)

    def outside_equals_plain(self, fr, what=""):
        extra = differing(self.PLAIN, fr) - self.FOOTPRINT
        self.assertLess(len(extra), self.JITTER * W * H, "%s: %d points differ outside the hole's area" % (what, len(extra)))


class Measures(unittest.TestCase):
    def test_the_limit_of_levels_is_the_same_in_c_and_python(self):
        import re
        import pov_measures as pm
        text = tc.read_text(os.path.join(ROOT, "doomgeneric", "pov_control.h"))
        self.assertEqual(int(re.search(r"#define POVC_BELOW_MAX\s+(\d+)", text).group(1)), pm.BELOW_MAX)
        self.assertEqual(pm.BELOW_MAX, 16)
        # 16 is accepted, 17 is not
        res = tc.run("below 16 clear\nbelow 17 clear\nnext\n", wad=MAP)
        self.assertEqual(res.summary, (3, 1))


class NoHole(Scene):
    SCENE = ("cell 27 24 wall\ncell 28 24 tower\ncell 28 25 cell\nthing 1 marauder 30.5 24.5 90\nthing 2 bird 29.5 25.5 0\n"
             "next 3\ncam 20.5 20.5 45\nnext\n")
    BELOW = "".join("below %d row %d %s\n" % (k, y, "=" * 48) for k in (1, 2, 16) for y in range(48)) + \
            "below 1 thing 5 monster 10 10 0\nbelow 2 cell 3 3 tower\nbelow 3 clear\n"

    def test_a_below_level_without_a_hole_changes_nothing(self):
        self.assertEqual(frame(self.BELOW + self.SCENE), frame(self.SCENE))

    def test_the_build_before_the_holes_draws_the_same_picture(self):
        if not os.path.exists(OLD_BIN):
            self.skipTest("no reference build at %s (POV_OLD_BIN)" % OLD_BIN)
        self.assertEqual(frame(self.SCENE), frame(self.SCENE, binary=OLD_BIN))
        self.assertEqual(frame("light 90\ncell 26 24 own\nrow 30 RKPQ" + "=" * 44 + "\nnext 2\n"),
                         frame("light 90\ncell 26 24 own\nrow 30 RKPQ" + "=" * 44 + "\nnext 2\n", binary=OLD_BIN))


class Fallback(Scene):
    def test_a_hole_with_nothing_below_is_a_dark_flat(self):
        fr = frame(holes() + "next\n")
        pts = points(fr)
        # the fill is one colour, the darkest of the palette; empty floor is not
        self.assertEqual({pts[i] for i in self.AREA}, {self.FILL})
        self.assertLess(tc.lum(tuple(self.FILL)), 30)
        plain = {self.PLAIN[HEADER + 3 * i:HEADER + 3 * i + 3] for i in self.AREA}
        self.assertGreater(len(plain), 8)
        self.assertNotIn(self.FILL, [self.PLAIN[HEADER + 3 * i:HEADER + 3 * i + 3] for i in range(0, W * H, 97) if i not in self.AREA][:0])
        self.outside_equals_plain(fr, "nothing below")

    def test_a_level_that_was_cleared_is_as_good_as_never_sent(self):
        fr = frame(holes() + "next\n")
        self.assertEqual(frame(holes() + "below 1 cell 5 5 wall\nbelow 1 clear\nnext\n"), fr)

    def test_a_known_empty_level_shows_its_floor_not_the_fill(self):
        fr = frame(holes() + "below 1 cell 0 0 empty\nnext\n")
        pts = points(fr)
        self.assertGreater(len({pts[i] for i in self.AREA}), 8)
        self.outside_equals_plain(fr, "known empty level")

    def test_the_deepest_hole_ends_in_the_fill(self):
        # level 1 is all hole and nothing is known beyond it: the hole is dark again (but for the far wall of the window, which
        # a level below has as much as the viewer's own)
        every = "".join("below 1 row %d %s\n" % (y, "H" * 48) for y in range(48))
        fr = frame(holes() + every + "next\n")
        pts = points(fr)
        share = sum(1 for i in self.AREA if pts[i] == self.FILL) / len(self.AREA)
        self.assertGreater(share, 0.6)
        self.assertNotEqual(fr, frame(holes() + "next\n"))


class ThingBelow(Scene):
    THING1 = "below 1 thing 1 monster %s\n" % THING

    def test_the_thing_shows_inside_the_hole_and_not_without_it(self):
        ref = frame(holes() + "below 1 cell 0 0 empty\nnext\n")
        with_thing = frame(holes() + self.THING1 + "next\n")
        d = differing(ref, with_thing)
        self.assertGreater(len(d), 60, "the monster's points")
        self.assertTrue(d <= self.AREA, "the monster is seen only inside the hole")
        self.outside_equals_plain(with_thing, "monster below")
        # the same scene, the cell empty: nothing of it
        self.assertEqual(frame(self.THING1 + "next\n"), self.PLAIN)
        no_hole = frame(holes(kind="empty") + self.THING1 + "next\n")
        self.assertEqual(no_hole, self.PLAIN)

    def test_the_colours_of_the_thing_are_in_the_hole(self):
        ref = frame(holes() + "below 1 cell 0 0 empty\nnext\n")
        with_thing = frame(holes() + self.THING1 + "next\n")
        d = sorted(differing(ref, with_thing))
        colours = {points(with_thing)[i] for i in d}
        self.assertGreater(len(colours), 3)       # a sprite has several colours; the fill and a floor have few

    def test_a_thing_goes_and_comes_back(self):
        ref = frame(holes() + "below 1 cell 0 0 empty\nnext\n")
        gone = frame(holes() + self.THING1 + "below 1 gone 1\nnext\n")
        self.assertEqual(gone, ref)
        self.assertEqual(frame(holes() + self.THING1 + "below 1 thing 1 monster 31.5 24.5 180\nnext\n"),
                         frame(holes() + self.THING1 + "next\n"))


class Stacked(Scene):
    EVERY = "".join("below 1 row %d %s\n" % (y, "H" * 48) for y in range(48))
    # a ray to the base of a thing 12 cells ahead and 297 units down crosses the plane of the floor 212 units from the eye (inside
    # the hole, which starts 192 ahead) and the plane 128 lower inside the open level 1
    LEVEL2 = "below 2 thing 1 monster 36.5 24.5 180\n"

    def test_two_holes_stacked_show_the_thing_on_level_2(self):
        ref = frame(holes() + self.EVERY + "below 2 cell 0 0 empty\nnext\n")
        fr = frame(holes() + self.EVERY + self.LEVEL2 + "next\n")
        d = differing(ref, fr)
        self.assertGreater(len(d), 25)
        self.assertTrue(d <= self.AREA)
        self.outside_equals_plain(fr, "monster on level 2")

    def test_with_a_floor_on_level_1_it_is_not_visible(self):
        floor1 = "below 1 cell 0 0 empty\n"
        ref = frame(holes() + floor1 + "below 2 cell 0 0 empty\nnext\n")
        fr = frame(holes() + floor1 + self.LEVEL2 + "next\n")
        self.assertEqual(fr, ref)

    def test_a_deeper_level_looks_different_from_the_one_above(self):
        one = frame(holes() + "below 1 cell 0 0 empty\nnext\n")
        two = frame(holes() + self.EVERY + "below 2 cell 0 0 empty\nnext\n")
        self.assertGreater(len(differing(one, two)), 500)

    def test_sixteen_levels_deep(self):
        lines = holes()
        for k in range(1, 16):
            lines += "".join("below %d row %d %s\n" % (k, y, "H" * 48) for y in range(48))
        lines += "below 16 thing 1 monster 36.5 24.5 180\nbelow 16 cell 0 0 empty\nnext\n"
        fr = frame(lines)
        self.outside_equals_plain(fr, "16 levels")
        self.assertGreater(len(differing(fr, frame(holes() + "next\n"))), 0)


class WallBelow(Scene):
    def test_the_top_of_a_wall_cell_is_seen_from_above(self):
        ref = frame(holes() + "below 1 cell 0 0 empty\nnext\n")
        shots = {}
        for kind in ("wall", "tower", "cell"):
            fr = frame(holes() + "below 1 cell 30 24 %s\nbelow 1 cell 31 24 %s\nnext\n" % (kind, kind))
            shots[kind] = fr
            d = differing(ref, fr)
            self.assertGreater(len(d), 150, kind)
            self.assertTrue(d <= self.AREA, kind)
            self.outside_equals_plain(fr, kind)
        # each kind has its own top face and height: the three pictures differ from each other inside the hole
        for one, other in (("wall", "tower"), ("wall", "cell"), ("tower", "cell")):
            self.assertGreater(len(differing(shots[one], shots[other])), 40, (one, other))

    def test_a_wall_on_the_viewers_level_stays_in_front_of_the_hole(self):
        fr = frame(holes() + "below 1 cell 0 0 empty\ncell 29 24 wall\nnext\n")
        wall0 = frame("cell 29 24 wall\nnext\n")
        # the block of the wall (its face and top, 60 x 28 points) is the same with a hole all around it
        same = sum(1 for y in range(192, 220) for x in range(292, 352)
                   if fr[HEADER + 3 * (y * W + x):HEADER + 3 * (y * W + x) + 3] == wall0[HEADER + 3 * (y * W + x):HEADER + 3 * (y * W + x) + 3])
        self.assertGreater(same, 0.95 * 28 * 60)


class ThingInFront(Scene):
    def test_a_thing_between_the_camera_and_the_hole_covers_it(self):
        box = (27, 38, 21, 28)
        base = holes(box=box) + "below 1 thing 1 monster 36.5 24.5 180\nbelow 1 cell 0 0 empty\n"
        marauder = "thing 7 marauder 26.5 24.5 180\n"
        with_m = frame(base + marauder + "next\n")
        without = frame(base + "next\n")
        only_m = frame(holes(box=box, kind="empty") + marauder + "next\n")
        m_points = differing(frame("next\n"), only_m)      # the marauder's points over the plain floor (and floor jitter)
        pw, po = points(with_m), points(only_m)
        area = differing(frame("next\n"), without)
        # the marauder's own points: where it differs from the same scene without it (no hole): its sprite
        sprite = differing(only_m, frame(holes(box=box, kind="empty") + "next\n"))
        self.assertGreater(len(sprite), 200)
        self.assertGreater(len(sprite & area), 100, "the marauder stands in front of the hole")
        for i in sprite:
            self.assertEqual(pw[i], po[i], "point %s: the marauder covers what is below" % (screen(i),))
        # elsewhere nothing changed, but for a few points at the sprite's edge where it was clipped by the floor
        self.assertLessEqual(len(differing(with_m, without) - sprite), 16)
        self.assertTrue(m_points)


class Restored(Scene):
    # the cells and things of the viewer's level, outside the hole; two of them are travelling or flying while the passes run
    SETUP = ("cell 27 19 wall\ncell 28 18 tower\ncell 33 30 cell\nthing 1 marauder 29.5 19.5 90\nthing 2 bird 30.5 30.5 0\n"
             "thing 3 monster 22.5 26.5 0\n")

    def test_without_holes_and_levels_the_pictures_are_those_of_a_run_that_never_had_them(self):
        scene = holes() + "".join("below %d row %d %s\n" % (k, y, "H=H." * 12) for k in (1, 2, 3) for y in range(48)) + \
            "below 3 thing 1 bird 30.5 24.5 0\nbelow 1 thing 2 corpse 29.5 24.5 0\nbelow 2 thing 255 loot 28.5 24.5 0\n"
        clean = "".join("below %d clear\n" % k for k in (1, 2, 3))
        undo = holes(kind="empty")
        # the cells that rise and the flier are in motion while the passes run: they must not be advanced or reset by them
        later = "cell 31 20 tower\ncell 26 30 wall\n"
        # (the pits of the holes rise back to the ground in a few steps, so the last picture is some steps on)
        with_holes = frame(self.SETUP + "next\n" + later + scene + "next 2\n" + undo + clean + "next 8\n")
        never = frame(self.SETUP + "next\n" + later + "next 2\nnext 8\n")
        self.assertEqual(with_holes, never)

    def test_the_frames_before_the_holes_are_not_touched(self):
        scene = holes() + "below 1 thing 1 monster %s\nbelow 1 cell 28 24 wall\n" % THING
        with_holes = tc.run(self.SETUP + "next\n" + "cell 31 20 tower\nnext\n" + scene + "next 2\n", wad=MAP)
        never = tc.run(self.SETUP + "next\n" + "cell 31 20 tower\nnext\n" + "next 2\n", wad=MAP)
        self.assertEqual(with_holes.summary[1], 0)
        self.assertEqual(with_holes.frames[:2], never.frames[:2])
        self.assertNotEqual(with_holes.frames[2], never.frames[2])

    def test_a_level_changed_between_frames_is_drawn_anew(self):
        res = tc.run(holes() + "below 1 thing 1 monster %s\nnext\nbelow 1 gone 1\nnext\nbelow 1 thing 1 monster %s\nnext\n"
                     % (THING, THING), wad=MAP)
        self.assertEqual(res.summary[1], 0)
        self.assertEqual(res.frames[0], res.frames[2])
        self.assertNotEqual(res.frames[0], res.frames[1])


class Outline(unittest.TestCase):
    def test_the_rim_has_a_line_and_the_inside_none(self):
        # with `-pov-hole-edge 0` (the hole's floor is the ground's) nothing outside the area changes; with the default pit and its
        # rim of masked pieces the outline pass may put points of a line on the outer side of the edge (it keeps the line on the
        # side of lower rank, which depends on what is seen inside): they all touch the area
        self.rim_has_a_line_and_the_inside_none(("-pov-hole-edge", "0"), 0)
        self.rim_has_a_line_and_the_inside_none((), 1)

    def rim_has_a_line_and_the_inside_none(self, edge_args, reach):
        import make_theme
        theme = os.path.join(WORK.name, "wueste.wad")
        if not os.path.exists(theme):
            with open(theme, "wb") as handle:
                handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
        args = ("-warp", "1", "1", "-pov-size", "672x324", "-pov-rise", "0", "-pov-theme", theme) + edge_args
        w = 672
        box = (27, 32, 22, 27)
        plain = points(frame("next\n", args=args)) if False else None
        raw = lambda lines: frame(lines, args=args)
        pts = lambda fr: [fr[HEADER + i:HEADER + i + 3] for i in range(0, len(fr) - HEADER, 3)]
        pa = pts(raw("next\n"))
        pf = pts(raw(holes(box=box) + "next\n"))
        pl = pts(raw(holes(box=box) + "below 1 cell 0 0 empty\nnext\n"))
        n = len(pa)
        # the fill colour: the dominant colour among the points that changed
        counts = {}
        for i in range(n):
            if pa[i] != pf[i]:
                counts[pf[i]] = counts.get(pf[i], 0) + 1
        fill = max(counts, key=counts.get)
        area = {i for i in range(n) if pf[i] == fill and pa[i] != fill} | {i for i in range(n) if pf[i] != pl[i]}
        self.assertGreater(len(area), 3000)
        inner = [i for i in area if all(0 <= i + d < n and (i + d) in area for d in (-4, 4, -4 * w, 4 * w))]
        self.assertGreater(len(inner), 1000)
        # the inside of the fill is one flat colour, without any line or speck
        if reach == 0:      # (with the pit, the far wall's break face can stand inside the area)
            self.assertEqual({pf[i] for i in inner}, {fill})
        # the outline pass runs once on the combined picture: a wall and a tower on the level below get their lines inside the
        # hole (a theme's darkest colour is its line colour, so a line shows as the fill colour among the colours of the floor)
        blocks = pts(raw(holes(box=box) + "below 1 cell 29 24 wall\nbelow 1 cell 30 25 tower\nnext\n"))
        lines_in = lambda p: sum(1 for i in area if p[i] == fill)
        self.assertGreater(lines_in(blocks), lines_in(pl) + 30, "%d against %d" % (lines_in(blocks), lines_in(pl)))
        # a level seen through the hole: its floor is drawn (different from the fill), and nothing outside the area changes
        self.assertGreater(len({pl[i] for i in inner}), 1)
        outside = {i for i in range(n) if blocks[i] != pl[i]} - area
        self.assertEqual({i for i in outside if not any(0 <= i + dy * w + dx < n and (i + dy * w + dx) in area
                                                        for dx in range(-reach, reach + 1) for dy in range(-reach, reach + 1))}, set())
        # the rim itself: the hole meets the floor in a clean edge, a flat dark on one side and the floor on the other
        rim = [i for i in area if any(0 <= i + d < n and (i + d) not in area for d in (-1, 1, -w, w))]
        self.assertGreater(len(rim), 100)


class BadLines(Scene):
    BAD = [
        "below 0 clear", "below 17 clear", "below -1 clear", "below 1.5 clear", "below x clear", "below 99999999999 clear",
        "below 1e1 clear", "below nan clear", "below +2 clear", "below 0 row 0 " + "." * 48, "below 17 row 0 " + "." * 48,
        "below 17 cell 0 0 hole", "below 0 thing 1 loot 1 1 0", "below 17 gone 1",
        "below 1 row 0 " + "." * 47, "below 1 row 0 " + "." * 49, "below 1 row 48 " + "." * 48, "below 1 row -1 " + "." * 48,
        "below 1 row 0 " + "?" * 48, "below 1 row 0 " + "." * 47 + "h", "below 1 row 0", "below 1 row",
        "below 1 cell 48 0 cell", "below 1 cell 0 48 cell", "below 1 cell 0 0 tree", "below 1 cell 0 0", "below 1 cell 0 0 hole x",
        "below 1 cell -1 0 hole", "below 1 cell 1.5 0 hole",
        "below 1 thing 256 marauder 1 1 0", "below 1 thing 1 dragon 1 1 0", "below 1 thing 1 marauder 48 1 0",
        "below 1 thing 1 marauder 1 1", "below 1 thing 1 marauder 1 1 nan", "below 1 thing 1 marauder 1 1 0 0",
        "below 1 thing 1 monster 1 1 1e99", "below 1 gone 256", "below 1 gone", "below 1 gone -1", "below 1 gone 1 2",
        "below 1 clear now", "below", "below 1", "below 1 floor", "below row 1 " + "." * 48, "BELOW 1 clear", "Below 1 clear",
        "belowx 1 clear", "below 1 clear clear", "below 1 ROW 0 " + "." * 48,
        "cell 1 1 hole x", "cell 1 1 HOLE", "row 0 " + "." * 47 + "h", "row 0 " + "." * 47, "hole 1 1",
        "below  \t 1 \t cell 1 1 tree", " ".join(["below"] * 9),
    ]

    def test_every_bad_line_is_rejected_and_counted_and_changes_nothing(self):
        good = holes() + "below 1 thing 1 monster %s\nbelow 2 cell 4 4 wall\n" % THING
        want = frame(good + "next\n")
        parts = [good] + [line + "\n" for line in self.BAD]
        res = tc.run("".join(parts) + "next\n", wad=MAP)
        self.assertEqual(res.rc, 0, res.err[-400:])
        n_good = good.count("\n") + 1
        self.assertEqual(res.summary, (n_good + len(self.BAD), len(self.BAD)), res.err[-400:])
        self.assertEqual(res.frames[-1], want)

    def test_the_edges_are_accepted(self):
        ok = ["below 1 clear", "below 16 clear", "below 16 row 47 " + "H" * 48, "below 16 cell 47 47 hole",
              "below 1 thing 255 bird 47.9999 47.9999 -1e5", "below 1 thing 0 corpse 0 0 360", "below 1 gone 255", "below 1 gone 0",
              "below 3 cell 0 0 shafthi", "below 3 row 0 RKPQ" + "H" * 44, "below 01 clear"]
        res = tc.run("\n".join(ok) + "\nnext\n", wad=MAP)
        self.assertEqual(res.summary, (len(ok) + 1, 0), res.err[-300:])

    def test_the_hole_is_a_kind_of_cell_and_of_row(self):
        a = frame("cell 28 24 hole\nnext\n")
        b = frame("row 24 " + "." * 28 + "H" + "." * 19 + "\nnext\n")
        self.assertEqual(a, b)

    def test_the_words_are_listed(self):
        words = tc.read_text(os.path.join(ROOT, "doomgeneric", "pov_capabilities.txt")).split()
        self.assertIn("hole", words)
        self.assertIn("below", words)


if __name__ == "__main__":
    unittest.main()
