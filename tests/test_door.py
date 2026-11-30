# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the kind `door` (`D`), the door in the middle of a standing wall, and of the heaps of rubble (cos20 #969;
COSMERGON.md, "Doors", "Rubble").

    python3 -m unittest tests.test_door

Standard library only; renders like tests.test_rubble.
"""

import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import make_theme  # noqa: E402
import pov_measures  # noqa: E402
from tests import test_control as tc  # noqa: E402
from tests import test_rubble as tr  # noqa: E402

SOURCE = os.path.join(ROOT, "doomgeneric", "pov_control.c")
MARAUDER = "thing 1 marauder 28.5 24.5 180\n"


def setUpModule():
    tr.setUpModule()


def tearDownModule():
    tr.tearDownModule()


def door_wall(door="door"):
    """The wall of tests.test_rubble (column 26, y 20..28, the camera at 24.5 24.5 looking east), its middle y 24, 25 `door`."""
    return tr.wall(door, (24, 25))


def covered(frame, base):
    """Points of the picture that differ from the picture of the empty field."""
    head = len(frame) - 3 * 672 * 324
    a, b = frame[head:], base[head:]
    return sum(1 for i in range(0, len(a), 3) if a[i:i + 3] != b[i:i + 3])


class Door(unittest.TestCase):
    def test_a_door_is_neither_open_ground_nor_the_wall_nor_rubble(self):
        for theme in (tr.THEME, None):
            pictures = {k: tr.render(door_wall(k) + "next\n", theme=theme) for k in ("door", "empty", "wall", "rubble")}
            self.assertEqual(len(set(pictures.values())), 4, theme)

    def test_through_the_gate_a_marauder_behind_it_is_seen(self):
        for theme in (tr.THEME, None):
            gate = tr.render(door_wall() + "next\n", theme=theme)
            self.assertNotEqual(tr.render(door_wall() + MARAUDER + "next\n", theme=theme), gate, theme)

    def test_the_gate_hangs_only_towards_open_ground(self):
        # a door between two walls with walls also before and behind it shows no gate: only the walls
        boxed = "".join("cell %d %d wall\n" % (x, y) for x in (25, 26, 27) for y in range(20, 29) if (x, y) not in
                        ((26, 24), (26, 25)))
        door = tr.render(boxed + "cell 26 24 door\ncell 26 25 door\nnext\n")
        empty = tr.render(boxed + "next\n".replace("next", "cell 26 24 empty\ncell 26 25 empty\nnext"))
        self.assertEqual(door, empty)

    def test_the_gate_goes_when_the_door_goes(self):
        before = tr.render(door_wall("empty") + "next\n")
        self.assertEqual(tr.render(door_wall() + "next\n" + door_wall("empty") + "next\n"), before)

    def test_the_theme_has_the_gate_open_between_its_bars(self):
        lumps = dict(make_theme.build_theme("wueste"))
        data = lumps["PQGATE"]
        width, height = (int.from_bytes(data[i:i + 2], "little") for i in (0, 2))
        self.assertEqual((width, height), (make_theme.GATE_W, make_theme.GATE_H))
        self.assertEqual(height, pov_measures.H_WALL, "as high as the wall: one texel to the unit upright")
        self.assertIn(make_theme.GATE.encode().ljust(8, b"\0"), lumps["TEXTURE1"])


RISE = 1200        # the default -pov-rise: the gate moves
GATE_STEPS = 16    # steps the gate takes: POV_H_WALL / ceil(POV_H_WALL * 1000 / (POV_GATE_MS * POV_STEPS_PER_SEC))


def frames(script, n):
    return script + "next\n" * n


class Gate(unittest.TestCase):
    """A door whose gate is down (`door_open`, `d`): a body of the owner touches it (cos20 #969 T5)."""

    def test_a_gate_sinks_until_the_door_is_open_ground(self):
        sunk = tr.render(door_wall() + "next\n" + frames(door_wall("door_open"), GATE_STEPS + 2), rise=RISE)
        empty = tr.render(door_wall() + "next\n" + frames(door_wall("empty"), GATE_STEPS + 2), rise=RISE)
        self.assertEqual(sunk, empty)

    def test_on_its_way_the_gate_is_neither_shut_nor_gone(self):
        half = tr.render(door_wall() + "next\n" + frames(door_wall("door_open"), GATE_STEPS // 2), rise=RISE)
        shut = tr.render(door_wall() + "next\n" + frames(door_wall(), GATE_STEPS // 2), rise=RISE)
        empty = tr.render(door_wall() + "next\n" + frames(door_wall("empty"), GATE_STEPS // 2), rise=RISE)
        self.assertNotEqual(half, shut)
        self.assertNotEqual(half, empty)

    def test_shut_again_it_rises_to_the_whole_gate(self):
        down_up = door_wall() + "next\n" + frames(door_wall("door_open"), GATE_STEPS + 2) + frames(door_wall(), GATE_STEPS + 2)
        shut = door_wall() + "next\n" + frames(door_wall(), 2 * GATE_STEPS + 4)
        self.assertEqual(tr.render(down_up, rise=RISE), tr.render(shut, rise=RISE))

    def test_seen_first_as_open_the_gate_is_down_at_once(self):
        self.assertEqual(tr.render(door_wall("door_open") + "next\n", rise=RISE),
                         tr.render(door_wall("empty") + "next\n", rise=RISE))

    def test_without_animation_it_is_down_at_once(self):
        self.assertEqual(tr.render(door_wall() + "next\n" + door_wall("door_open") + "next\n"),
                         tr.render(door_wall() + "next\n" + door_wall("empty") + "next\n"))

    def test_the_row_character_is_d(self):
        row = "row 24 " + "." * 26 + "d" + "." * 21 + "\nrow 25 " + "." * 26 + "d" + "." * 21 + "\n"
        by_rows = tr.render(tr.wall() + "next\n" + row + "next\n")
        self.assertEqual(by_rows, tr.render(door_wall("door_open") + "next\n"))


class Heaps(unittest.TestCase):
    def test_the_measures_match_the_source(self):
        text = tc.read_text(SOURCE)
        for name, value in (("POV_RUBBLE_STEP", pov_measures.RUBBLE_STEP), ("POV_RUBBLE_LEVELS", pov_measures.RUBBLE_LEVELS)):
            self.assertEqual(int(re.search(r"#define %s\s+(\d+)" % name, text).group(1)), value, name)
        self.assertLess(pov_measures.H_RUBBLE_MOST, 41, "the eye looks over the highest heap")

    def test_heaps_of_three_heights_occur(self):
        # one cell of rubble before the camera, moved along the world (`origin`): its picture takes three forms
        pictures = set()
        for x in range(0, 24):
            pictures.add(tr.render("origin %d 0\ncell 26 24 rubble\nnext\n" % x, theme=None))
        self.assertGreaterEqual(len(pictures), pov_measures.RUBBLE_LEVELS)

    def test_a_breach_ten_cells_away_shows_at_least_its_share_of_the_wall(self):
        # the reference is the whole wall at the same place: a heap shows at least its mean height's share of the wall's
        # picture (24 / 64). Measured 30.11.2026: before #969 0.263 (flat, sand-coloured gaps), now 0.429.
        breach = "".join("cell 34 %d rubble\n" % y for y in range(18, 31)) + "next\n"
        wall = "".join("cell 34 %d wall\n" % y for y in range(18, 31)) + "next\n"
        base = tr.render("next\n")
        mean = pov_measures.H_RUBBLE + pov_measures.RUBBLE_STEP * (pov_measures.RUBBLE_LEVELS - 1) / 2
        share = covered(tr.render(breach), base) / covered(tr.render(wall), base)
        self.assertGreaterEqual(share, mean / pov_measures.H_WALL, share)

if __name__ == "__main__":
    unittest.main()
