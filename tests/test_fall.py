# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of falling (doomgeneric/pov_control.c `z_glide`, `thing_look`, `commit`, r_things.c `pov_sub_column`; COSMERGON.md,
"Falling"; capability word `fall`).

    python3 -m unittest tests.test_fall

`cam <x> <y> <angle> <z>` and `thing <id> <kind> <x> <y> <angle> <z>` take the height of the feet over the floor; the camera and the
things glide to a new height in 14 steps; a marauder whose z is lower than in its last line shows the fall look until 14 steps
after; a thing under the floor of a hole is seen through the hole, under any other floor it is hidden.
Standard library only; starts the headless binary like tests.test_control. Builds: the program (POV_BIN), the program built with
NO_FALL=1 (made here when missing) and, optional, the state before this change (out/old/pov-before-fall, POV_OLD_BIN).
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
from tests import test_fight as tf  # noqa: E402

OLD_BIN = os.environ.get("POV_OLD_BIN") or os.path.join(ROOT, "out", "old", "pov-before-fall")
NOFALL_BIN = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless-nofall")
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
GLIDE = 14                          # steps of a glide (400 ms at 35 steps a second)
EYE_CAM = "cam 24.5 24.5 0"
HOLE = [(x, y) for x in range(26, 34) for y in range(21, 29)]       # the camera at 24.5, 24.5 looks east at it
HOLES = "".join("cell %d %d hole\n" % c for c in HOLE)


def setUpModule():
    # the helpers of test_fight keep their files in its directory, which its tearDownModule removes: make it again if it is gone
    os.makedirs(tf.WORK.name, exist_ok=True)
    tf._themes.clear()
    tf.setUpModule()
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    if not os.path.exists(NOFALL_BIN):
        subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "NO_FALL=1", "-j4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tearDownModule():
    WORK.cleanup()


def frames(lines, binary=None, theme=None, rejected=0, extra=()):
    """The pictures of a run on the flat map, without a theme unless one is named; `extra`: more words of the command line."""
    args = ["-warp", "1", "1"] + (["-pov-theme", theme] if theme else []) + list(extra)
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run([binary or tc.BIN, "-iwad", tc.IWAD, "-file", MAP, "-pov-control"] + args, input=lines.encode("ascii"),
                              env=tc.engine_env(out), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
        res = tc.Result(proc.returncode, proc.stderr.decode("ascii", "replace"), tc.read_frames(out))
    assert res.rc == 0, res.err
    assert res.summary[1] == rejected, res.err
    return res.frames


def wall_top(z, steps=30, x=320):
    """The first row of a wall 3 cells ahead in the column x, seen from a camera whose feet are at z (a lower eye sees it higher)."""
    with_wall = frames("cell 27 24 wall\n%s %s\nnext %d\n" % (EYE_CAM, z, steps))
    without = frames("%s %s\nnext %d\n" % (EYE_CAM, z, steps))
    rows = []
    for a, b in zip(with_wall, without):
        rows.append(min(y for y in range(tc.H) if tc.pixel(a, x, y) != tc.pixel(b, x, y)))
    return rows


class Camera(unittest.TestCase):
    def test_z_zero_is_the_eye_of_a_camera_without_z_byte_for_byte(self):
        a = frames("cell 27 24 wall\n%s\nnext 3\n" % EYE_CAM)
        self.assertEqual(frames("cell 27 24 wall\n%s 0\nnext 3\n" % EYE_CAM), a)

    def test_a_lower_camera_sees_the_wall_higher_and_a_higher_one_lower(self):
        flat, low, high = wall_top(0)[-1], wall_top(-30)[-1], wall_top(60)[-1]
        self.assertLess(low, flat)
        self.assertGreater(high, flat)

    def test_the_eye_glides_to_the_height_in_14_steps_and_stays(self):
        rows = wall_top(-30, steps=20)
        self.assertEqual(len(set(rows[GLIDE - 1:])), 1, rows)          # from the 14th picture on the eye stands
        self.assertNotEqual(rows[GLIDE - 2], rows[GLIDE - 1], rows)    # and the picture before it was still on its way
        part = rows[:GLIDE]
        self.assertEqual(part, sorted(part, reverse=True), rows)       # the wall rises on the screen, never back

    def test_a_new_height_glides_from_the_height_shown_not_from_the_line_before(self):
        a = frames("cell 27 24 wall\n%s -30\nnext 7\n%s 40\nnext 1\n" % (EYE_CAM, EYE_CAM))
        b = frames("cell 27 24 wall\n%s 0\nnext 7\n%s 40\nnext 1\n" % (EYE_CAM, EYE_CAM))
        self.assertNotEqual(a[-1], b[-1])

    def test_another_field_shown_sets_the_height_at_once(self):
        snap = frames("world 0 0 0 4 128\n%s 88\nnext\n" % EYE_CAM)
        again = frames("world 0 0 0 5 128\n%s -40\nnext 20\nworld 0 0 0 4 128\n%s 88\nnext\n" % (EYE_CAM, EYE_CAM))
        self.assertEqual(again[-1], snap[-1])
        glide = frames("%s -40\nnext 20\n%s 88\nnext\n" % (EYE_CAM, EYE_CAM))
        self.assertNotEqual(glide[-1], snap[-1])


class Marauder(unittest.TestCase):
    def standing(self, z, theme, steps=1, binary=None):
        return frames(tf.CAM + tf.thing().rstrip() + " %d\nnext %d\n" % (z, steps), theme=theme, binary=binary)[-1]

    def test_a_marauder_that_sinks_shows_the_fall_look_until_14_steps_after_the_last_lowering(self):
        fall_first = tf.marauder_first(9)       # a theme whose first look, the one a standing marauder shows, is the fall
        lines = tf.CAM + tf.thing().rstrip() + " 80\nnext\n" + tf.thing().rstrip() + " 40\n"
        got = frames(lines + "next %d\n" % (GLIDE + 3), theme=tf.THEME)
        self.assertEqual(got[GLIDE], self.standing(40, fall_first))
        self.assertEqual(got[GLIDE + 1], self.standing(40, tf.THEME))                  # 0.4 s after the lowering it stands again
        self.assertNotEqual(got[GLIDE], got[GLIDE + 1])
        # a second lowering at the end of the first prolongs it: 14 steps later the marauder stands, not before
        again = frames(lines + "next %d\n" % GLIDE + tf.thing().rstrip() + " 10\nnext %d\n" % (GLIDE + 1), theme=tf.THEME)
        self.assertEqual(again[-2], self.standing(10, fall_first))
        self.assertEqual(again[-1], self.standing(10, tf.THEME))

    def test_a_marauder_that_does_not_sink_does_not_fall(self):
        up = frames(tf.CAM + tf.thing().rstrip() + " 40\nnext\n" + tf.thing().rstrip() + " 80\nnext 3\n", theme=tf.THEME)
        for k in (1, 2, 3):
            self.assertNotEqual(up[k], self.standing(80, tf.marauder_first(9)))
        same = frames(tf.CAM + tf.thing().rstrip() + " 40\nnext\n" + tf.thing().rstrip() + " 40\nnext 3\n", theme=tf.THEME)
        self.assertEqual(same[-1], self.standing(40, tf.THEME))

    def test_a_thing_glides_to_its_height_in_14_steps(self):
        base = tf.CAM + tf.thing("loot").rstrip()
        start = frames(base + " 100\nnext\n")[-1]
        got = frames(base + " 100\nnext\n" + tf.thing("loot").rstrip() + " 0\nnext %d\n" % (GLIDE + 2))
        self.assertEqual(got[GLIDE], frames(base + " 0\nnext\n")[-1])
        self.assertEqual(got[GLIDE + 1], got[GLIDE])
        self.assertNotEqual(got[GLIDE - 1], got[GLIDE])
        self.assertNotIn(start, got[1:])
        self.assertNotEqual(got[6], got[GLIDE])


class Hole(unittest.TestCase):
    CELL = tf.CAM

    def scene(self, thing=""):
        return frames(HOLES + self.CELL + thing + "next\n", theme=tf.THEME)[-1]

    def test_a_thing_under_the_floor_of_a_hole_is_seen_through_the_hole(self):
        empty = self.scene()
        self.assertNotEqual(self.scene("thing 1 marauder 29.5 24.5 180 -60\n"), empty)
        self.assertNotEqual(self.scene("thing 1 monster 29.5 24.5 180 -60\n"), empty)

    def test_the_rim_of_the_hole_hides_what_is_deep_under_the_floor(self):
        self.assertEqual(self.scene("thing 1 marauder 29.5 24.5 180 -300\n"), self.scene())

    def test_a_thing_standing_on_the_hole_covers_it_as_before(self):
        self.assertNotEqual(self.scene("thing 1 marauder 29.5 24.5 180\n"), self.scene())
        self.assertEqual(self.scene("thing 1 marauder 29.5 24.5 180 0\n"), self.scene("thing 1 marauder 29.5 24.5 180\n"))

    def test_the_levels_below_are_drawn_behind_it(self):
        both = frames(HOLES + "below 1 cell 0 0 empty\n" + self.CELL + "thing 1 marauder 29.5 24.5 180 -60\nnext\n", theme=tf.THEME)[-1]
        self.assertNotEqual(both, self.scene())
        self.assertNotEqual(both, frames(HOLES + "below 1 cell 0 0 empty\n" + self.CELL + "next\n", theme=tf.THEME)[-1])

    def test_under_a_floor_that_is_no_hole_the_thing_is_hidden(self):
        plain = frames(self.CELL + "next\n", theme=tf.THEME)[-1]
        for z in (-1, -30, -300):
            self.assertEqual(frames(self.CELL + "thing 1 marauder 25.5 24.5 180 %d\nnext\n" % z, theme=tf.THEME)[-1], plain, z)
        self.assertNotEqual(frames(self.CELL + "thing 1 marauder 25.5 24.5 180 0\nnext\n", theme=tf.THEME)[-1], plain)

    def test_a_thing_that_sinks_into_the_hole_comes_into_sight(self):
        got = frames(HOLES + self.CELL + "thing 1 monster 29.5 24.5 180 0\nnext\nthing 1 monster 29.5 24.5 180 -60\nnext %d\n" % GLIDE,
                     theme=tf.THEME)
        self.assertEqual(got[-1], self.scene("thing 1 monster 29.5 24.5 180 -60\n"))
        self.assertNotEqual(got[0], got[-1])
        self.assertNotEqual(got[-1], self.scene())


class Without(unittest.TestCase):
    ZLINES = ["cam 24.5 24.5 0 10", "cam 24.5 24.5 0 -128", "thing 1 marauder 25.5 24.5 180 -5"]

    def test_the_program_without_the_word_does_not_know_a_z(self):
        res = tf.run_with(NOFALL_BIN, None, "\n".join(self.ZLINES) + "\nnext\n")
        self.assertEqual(res.rc, 0, res.err)
        self.assertEqual(res.summary, (4, 3))

    def test_a_program_with_the_word_rejects_z_out_of_range_or_not_whole(self):
        bad = ["cam 24.5 24.5 0 129", "cam 24.5 24.5 0 -129", "cam 24.5 24.5 0 1.5", "cam 24.5 24.5 0 x", "cam 24.5 24.5 0 1 2",
               "cam 24.5 24.5 0 fall", "thing 1 marauder 25 24 0 129", "thing 1 marauder 25 24 0 -2049", "thing 1 marauder 25 24 0 0.5",
               "thing 1 marauder 25 24 0 nan", "thing 1 marauder 25 24 0 1 1", "below 1 thing 1 marauder 25 24 0 -5"]
        res = tf.run_with(tc.BIN, None, "\n".join(bad) + "\nnext\n")
        self.assertEqual(res.summary, (len(bad) + 1, len(bad)), res.err)
        ok = ["cam 24.5 24.5 0 128", "cam 24.5 24.5 0 -128", "cam 24.5 24.5 0 0", "thing 1 marauder 25 24 0 128",
              "thing 1 marauder 25 24 0 -2048", "thing 1 monster 25 24 0 -1"]
        res = tf.run_with(tc.BIN, None, "\n".join(ok) + "\nnext\n")
        self.assertEqual(res.summary, (len(ok) + 1, 0), res.err)

    def test_the_word_is_listed_and_its_build_lists_without_it(self):
        words = tc.read_text(os.path.join(ROOT, "doomgeneric", "pov_capabilities.txt")).split()
        self.assertIn("fall", words)
        beside = os.path.join(ROOT, "doomgeneric", "capabilities-nofall")
        self.assertEqual(tc.read_text(beside).split(), [w for w in words if w != "fall"])

    SCENE = ("cell 27 24 wall\n" + HOLES + "below 1 cell 0 0 empty\nthing 1 marauder 29.5 24.5 180\nthing 2 bird 27.5 26.5 0\nnext\n"
             + "".join("thing 1 marauder %.2f 24.5 180\ncam 24.5 24.5 %d\nnext\n" % (29.5 + 0.01 * k, 3 * k) for k in range(30)))

    def test_without_a_line_with_z_the_pictures_are_those_of_the_program_without_the_word(self):
        self.assertEqual(frames(self.SCENE, theme=tf.THEME), frames(self.SCENE, binary=NOFALL_BIN, theme=tf.THEME))

    @unittest.skipUnless(os.path.exists(OLD_BIN), "no build of the state before (out/old/pov-before-fall)")
    def test_without_a_line_with_z_the_pictures_are_those_of_the_state_before(self):
        # the holes of the scene have no depth in the build before: `-pov-hole-edge 0` (an old build does not know the word)
        no_pit = ("-pov-hole-edge", "0")
        self.assertEqual(frames(self.SCENE, theme=tf.THEME, extra=no_pit), frames(self.SCENE, binary=OLD_BIN, theme=tf.THEME, extra=no_pit))


if __name__ == "__main__":
    unittest.main()
