# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the thrown thing (`throw id x0 y0 ms`), the explosion (`blast x y n`) and the dust of a wall or tower that comes down
(cos20 #1254); COSMERGON.md, "Effects".

    python3 -m unittest tests.test_blast

Standard library only; starts the headless binary like tests.test_effects, whose theme, map and build without the effects it uses.
The pictures of that build are the reference for "no dust".
"""

import hashlib
import os
import re
import subprocess
import tempfile
import time
import unittest

from tests import test_control as tc
from tests import test_effects as te

CAM = "cam 24.5 24.5 0\n"
NEAR = "cam 26.5 24.5 0\n"              # 384 units (12 m) from AT
AT = "29.5 24.5"
FLASH = (232, 197, 71)                  # the theme's own colour: in these scenes only the flash (MISL H) has it
FIRE = (240, 200, 80)                   # the band's gold: the fire
THING = "thing 3 bomb %s 0\n" % AT
STEP_END = 60                           # an explosion is over after at most this many steps


def setUpModule():
    te.setUpModule()


def tearDownModule():
    te.tearDownModule()


def run(lines, rise="0", binary=None, theme=True, trace=False):
    """(frames, stderr) of a blocking run; `rise` None: the default travel of the cells; `trace`: their heights and looks on stderr."""
    cmd = [binary or tc.BIN, "-iwad", tc.IWAD, "-file", te.MAP, "-pov-control", "-warp", "1", "1", "-pov-size", "672x324"]
    cmd += ["-pov-rise", rise] if rise is not None else []
    cmd += ["-pov-theme", te.THEME] if theme else []
    with tempfile.TemporaryDirectory() as out:
        env = dict(tc.engine_env(out), **({"POV_RISE_TRACE": "1"} if trace else {}))
        proc = subprocess.run(cmd, input=lines.encode("ascii"), env=env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, timeout=120)
        err = proc.stderr.decode("ascii", "replace")
        assert proc.returncode == 0, err[-2000:]
        assert not (tc.SANITIZED and tc.sanitizer_findings(err)), tc.sanitizer_findings(err)
        return [bytes(f) for f in tc.read_frames(out)], err


def sums(frames):
    """A short name for each picture: lists of whole pictures would take minutes to report a difference."""
    return [hashlib.sha256(f).hexdigest()[:12] for f in frames]


def changed(a, b):
    """The points (x, y) in which two pictures differ."""
    w, _h, p = te.pixels(a)
    q = te.pixels(b)[2]
    return [(i // 3 % w, i // 3 // w) for i in range(0, len(p), 3) if p[i:i + 3] != q[i:i + 3]]


def middle(points):
    return (sum(x for x, _y in points) / len(points), sum(y for _x, y in points) / len(points))


def of_colour(frame, colour):
    data, want = te.pixels(frame)[2], bytes(colour)
    return sum(1 for i in range(0, len(data), 3) if data[i:i + 3] == want)


class Lines(unittest.TestCase):
    def test_good_lines_are_taken_and_bad_ones_rejected(self):
        good = THING + "throw 3 25.5 24.5 100\nthrow 3 0 47.9 5000\nblast 0 0 1\nblast 47.9 47.9 9\n"
        bad = ["blast", "blast 1 1", "blast 1 1 0", "blast 1 1 10", "blast 48 1 1", "blast 1 -1 1", "blast 1 1 1.5", "blast 1 1 1 1",
               "throw", "throw 3 1 1", "throw 4 1 1 500", "throw 256 1 1 500", "throw 3 48 1 500", "throw 3 1 1 99", "throw 3 1 1 5001",
               "throw 3 1 1 500.5", "throw 3 1 1 500 1"]
        _f, err = run(CAM + good + "".join(line + "\n" for line in bad) + "next 1\n")
        self.assertEqual(te.rejected(err), len(bad), err)


class Throw(unittest.TestCase):
    START = "29.5 27.5"                 # three cells to the left of the target

    @classmethod
    def setUpClass(cls):
        cls.empty = run(CAM + "next 1\n")[0][-1]
        cls.lying = run(CAM + THING + "next 1\n")[0][-1]
        # picture 0: the thing lies; picture 1 + s: step s of the flight of 35 steps
        cls.frames, cls.err = run(CAM + THING + "next 1\nthrow 3 %s 1000\nnext 45\n" % cls.START)

    def at(self, frame):
        points = changed(frame, self.empty)
        self.assertTrue(points, "the thing is seen")
        return middle(points)

    def test_from_the_start_over_the_top_to_its_place(self):
        self.assertEqual(te.rejected(self.err), 0, self.err)
        rest = self.at(self.lying)
        start, mid, late = self.at(self.frames[1]), self.at(self.frames[18]), self.at(self.frames[34])
        self.assertLess(start[0], rest[0] - 150, "it starts on the left")
        self.assertLess(start[0], mid[0])
        self.assertLess(mid[0], late[0])
        self.assertLess(mid[1], start[1] - 5, "highest in the middle")
        self.assertLess(mid[1], late[1] - 5)
        for frame in self.frames[36:]:
            self.assertEqual(frame, self.lying, "after its time: the picture without the line")

    def test_a_new_place_moves_the_end_and_the_clock_goes_on(self):
        other = "thing 3 bomb 29.5 21.5 0\n"
        frames, _e = run(CAM + THING + "next 1\nthrow 3 %s 1000\nnext 10\n" % self.START + other + "next 30\n")
        there = run(CAM + other + "next 1\n")[0][-1]
        self.assertNotEqual(frames[30], there, "still on its way")
        self.assertEqual(frames[36], there)

    def test_gone_ends_it_and_the_line_again_starts_over(self):
        frames, _e = run(CAM + THING + "next 1\nthrow 3 %s 1000\nnext 5\ngone 3\nnext 1\n" % self.START + THING + "next 1\n")
        self.assertNotEqual(frames[3], self.lying)
        self.assertEqual(frames[6], self.empty)
        self.assertEqual(frames[7], self.lying)
        again, _e = run(CAM + THING + "next 1\nthrow 3 %s 1000\nnext 20\nthrow 3 %s 1000\nnext 1\n" % (self.START, self.START))
        self.assertEqual(again[21], self.frames[1])

    def test_it_does_not_fill_the_eye_of_the_thrower(self):
        frames, err = run(CAM + THING + "next 1\nthrow 3 24.5 24.5 1000\nnext 45\n")
        self.assertEqual(te.rejected(err), 0, err)
        self.assertEqual(frames[1], self.empty)
        self.assertNotEqual(frames[18], self.empty)
        self.assertEqual(frames[-1], self.lying)

    def test_the_flight_goes_on_when_the_window_moves(self):
        moved, _e = run("origin 0 0\n" + CAM + THING + "throw 3 %s 1000\nnext 10\norigin 1 0\ncam 23.5 24.5 0\nthing 3 bomb 28.5 24.5 0\nnext 30\n"
                        % self.START)
        there, _e = run("origin 1 0\ncam 23.5 24.5 0\nthing 3 bomb 28.5 24.5 0\nthrow 3 28.5 27.5 1000\nnext 40\n")
        self.assertEqual(sums(moved[10:]), sums(there[10:]))

    def test_without_a_theme_the_line_is_taken_and_the_thing_lies(self):
        frames, err = run(CAM + THING + "next 1\nthrow 3 %s 1000\nnext 3\n" % self.START, theme=False)
        self.assertEqual(te.rejected(err), 0, err)
        self.assertEqual(frames[2], frames[0])


class Blast(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = run(NEAR + "next 1\n")[0][-1]
        cls.one, cls.err = run(NEAR + "blast %s 1\nnext 62\n" % AT)      # picture s: step s

    def test_first_bright_then_dust_then_the_old_picture(self):
        self.assertEqual(te.rejected(self.err), 0, self.err)
        self.assertGreater(of_colour(self.one[0], FLASH), 500, "the flash")
        self.assertGreater(of_colour(self.one[6], FIRE), 500, "the fire")
        self.assertEqual(of_colour(self.one[3], FLASH), 0, "the flash is short")
        for step in (30, 50):
            self.assertEqual(of_colour(self.one[step], FIRE), 0)
            self.assertGreater(len(changed(self.one[step], self.base)), 1000, "smoke and dust")
        for frame in self.one[STEP_END:]:
            self.assertEqual(frame, self.base)

    def test_more_bombs_cover_more_and_the_same_lines_give_the_same_pictures(self):
        five, _e = run(NEAR + "blast %s 5\nnext 62\n" % AT)
        self.assertGreater(len(changed(five[10], self.base)), 1.2 * len(changed(self.one[10], self.base)))
        self.assertEqual(five[-1], self.base)
        self.assertEqual(sums(run(NEAR + "blast %s 1\nnext 62\n" % AT)[0]), sums(self.one))

    def test_at_most_three_flashes_a_second(self):
        lines = CAM + "".join("blast 30.5 %d.5 1\nnext 4\n" % (20 + i) for i in range(10)) + "next 20\n"
        frames, err = run(lines)
        self.assertEqual(te.rejected(err), 0, err)
        lit = [of_colour(f, FLASH) > 0 for f in frames]
        onsets = [i for i, on in enumerate(lit) if on and (i == 0 or not lit[i - 1])]
        self.assertGreaterEqual(len(onsets), 3)
        self.assertGreaterEqual(min(b - a for a, b in zip(onsets, onsets[1:])), 12, onsets)

    def test_near_there_is_no_flash_and_nearer_no_fire(self):
        frames, _e = run("cam 28.0 24.5 0\nblast %s 1\nnext 20\n" % AT)         # 192 units
        self.assertEqual(sum(of_colour(f, FLASH) for f in frames), 0)
        self.assertGreater(of_colour(frames[6], FIRE), 500)
        near = run("cam 29.0 24.5 0\nnext 1\n")[0][-1]
        frames, _e = run("cam 29.0 24.5 0\nblast %s 1\nnext 30\n" % AT)         # 64 units
        self.assertEqual(sum(of_colour(f, FLASH) + of_colour(f, FIRE) for f in frames), 0)
        self.assertGreater(len(changed(frames[20], near)), 1000, "smoke and dust stay")

    def test_a_fifth_takes_the_place_of_the_oldest(self):
        lines = ["blast 30.5 %d.5 1\n" % y for y in (18, 21, 24, 27, 30)]
        five, _e = run(CAM + "".join(lines) + "next 20\n")
        last_four, _e = run(CAM + "".join(lines[1:]) + "next 20\n")
        self.assertEqual(five[10], last_four[10])
        self.assertNotEqual(five[10], run(CAM + "next 1\n")[0][-1])

    def test_it_keeps_its_place_in_the_world_when_the_window_moves(self):
        moved, _e = run("origin 0 0\n" + NEAR + "blast %s 5\nnext 10\norigin 1 0\ncam 25.5 24.5 0\nnext 50\n" % AT)
        there, _e = run("origin 1 0\ncam 25.5 24.5 0\nblast 28.5 24.5 5\nnext 60\n")
        self.assertEqual(sums(moved[10:]), sums(there[10:]))
        self.assertNotEqual(there[10], there[-1])
        gone, _e = run("origin 0 0\n" + NEAR + "blast %s 5\nnext 10\norigin 40 0\nnext 1\n" % AT)
        self.assertEqual(gone[-1], run("origin 40 0\n" + NEAR + "next 1\n")[0][-1], "outside the window it is over")

    def test_over_a_hole_it_stands_on_the_ground_not_in_the_pit(self):
        hole = "".join("cell %d %d hole\n" % (x, y) for x in range(28, 32) for y in range(23, 26))

        def foot(cells):
            frame = run(NEAR + cells + "next 1\nblast %s 1\nnext 8\n" % AT)[0][-1]
            w, _h, data = te.pixels(frame)
            return max(i // 3 // w for i in range(0, len(data), 3) if data[i:i + 3] == bytes(FIRE))
        self.assertEqual(foot(hole), foot(""))

    def test_without_a_theme_the_line_is_taken_and_nothing_drawn(self):
        frames, err = run(NEAR + "blast %s 5\nnext 10\n" % AT, theme=False)
        self.assertEqual(te.rejected(err), 0, err)
        self.assertEqual(frames[5], run(NEAR + "next 1\n", theme=False)[0][-1])

    def test_live_it_plays_and_leaves_the_old_picture(self):
        with tempfile.TemporaryDirectory() as out:
            cmd = [tc.BIN, "-iwad", tc.IWAD, "-file", te.MAP, "-pov-control", "-warp", "1", "1", "-pov-size", "672x324",
                   "-pov-theme", te.THEME]
            with open(os.path.join(out, "log"), "wb") as log:
                proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=log,
                                        env=tc.engine_env(out, live=True, every=1))
                proc.stdin.write((CAM + THING + "throw 3 27.5 26.5 500\nblast 30.5 22.5 2\n").encode("ascii"))
                proc.stdin.flush()
                time.sleep(3.0)
                proc.stdin.close()
                self.assertEqual(proc.wait(timeout=30), 0)
            frames = [bytes(f) for f in tc.read_frames(out)]
        self.assertGreater(len(frames), 10)
        # (under the horizon only: live, the clouds drift on the clock)
        w, h, last = te.pixels(frames[-1])
        self.assertEqual(last[w * h // 2 * 3:], te.pixels(run(CAM + THING + "next 1\n")[0][-1])[2][w * h // 2 * 3:])


class Collapse(unittest.TestCase):
    """The reference is the build without the effects: it lets the cells travel and draws no dust."""

    WALL = "".join("cell 30 %d wall\n" % y for y in range(22, 27))
    FALLS = "".join("cell 30 %d rubble\n" % y for y in range(22, 27))
    TOWER = "cell 30 24 tower\n"
    DOWN = "cell 30 24 tower_down\n"

    def both(self, lines, rise=None):
        got, err = run(lines, rise=rise)
        self.assertEqual(te.rejected(err), 0, err)
        return got, run(lines, rise=rise, binary=te.BIN_NO)[0]

    def dust(self, stands, falls, least):
        got, plain = self.both(NEAR + stands + "next 1\n" + falls + "next 70\n")
        self.assertGreater(len(changed(got[8], plain[8])), least, "dust")
        self.assertEqual(got[-1], plain[-1], "and then the old picture")

    def test_a_wall_and_a_tower_raise_dust(self):
        self.dust(self.WALL, self.FALLS, 1000)
        self.dust(self.TOWER, self.DOWN, 1000)

    def test_a_tower_of_four_cells_comes_down_as_one(self):
        cells = [(x, y) for x in (30, 31) for y in (24, 25)]
        self.dust("".join("cell %d %d tower\n" % c for c in cells), "".join("cell %d %d tower_down\n" % c for c in cells), 1000)

    def test_what_falls_keeps_its_face_until_it_is_down(self):
        for stands, falls in ((self.WALL, self.FALLS), (self.TOWER, self.DOWN)):
            _f, err = run(NEAR + stands + "next 2\n" + falls + "next 70\n", rise=None, trace=True)
            looks = {}
            for m in re.finditer(r"^rise: frame=(\d+) cell=(\d+) h=(-?\d+) kind=(\d+) look=(\d+)$", err, re.M):
                frame, cell, height, kind, look = (int(v) for v in m.groups())
                looks.setdefault(cell, []).append((frame, height, kind, look))
            self.assertTrue(looks)
            for way in looks.values():
                stood, down = way[0][3], way[-1]
                self.assertEqual(down[2], down[3], "down: the look of the rubble")
                self.assertNotEqual(stood, down[3])
                for _frame, height, _kind, look in way:
                    self.assertEqual(look, down[3] if height == down[1] else stood)

    def test_the_dust_goes_on_when_the_window_moves(self):
        there = "".join("cell 29 %d rubble\n" % y for y in range(22, 27))
        got, plain = self.both("origin 0 0\n" + NEAR + self.WALL + "next 1\n" + self.FALLS + "next 8\norigin 1 0\ncam 25.5 24.5 0\n"
                               + self.WALL.replace(" wall", " empty") + there + "next 60\n")
        self.assertGreater(len(changed(got[12], plain[12])), 1000)
        self.assertEqual(got[-1], plain[-1])

    def test_no_dust_when_the_window_is_set_anew_or_nothing_travels(self):
        self.dust(self.WALL, self.FALLS, 1000)                                      # (the travel does raise it)
        for stands, falls in ((self.WALL, self.FALLS), (self.TOWER, self.DOWN)):
            for name, lines, rise in (("first picture", NEAR + stands + falls + "next 20\n", None),
                                      ("origin", NEAR + stands + "next 1\norigin 0 0\n" + falls + "next 20\n", None),
                                      ("another field", "world 0 0 0 5 48\n" + NEAR + stands + "next 1\nworld 1 0 0 5 48\n"
                                       + falls + "next 20\n", None),
                                      ("-pov-rise 0", NEAR + stands + "next 1\n" + falls + "next 20\n", "0")):
                got, plain = self.both(lines, rise=rise)
                self.assertEqual(sums(got), sums(plain), name)


class Full(unittest.TestCase):
    def test_a_full_window_with_everything_at_once_does_not_end_the_view(self):
        things = "".join("thing %d marauder %d.5 %d.5 180\n" % (i, 28 + i // 16, 16 + i % 16) for i in range(256))
        walls = [(x, y) for x in (27, 34, 38) for y in range(14, 35) if (x, y) != (27, 24)]
        stands = "".join("cell %d %d wall\n" % c for c in walls) + "cell 27 24 tower\n"
        falls = "".join("cell %d %d rubble\n" % c for c in walls) + "cell 27 24 tower_down\n"
        busy = "".join("shot %d 90\n" % i for i in range(8))
        busy += "".join("comet c%d 33 %d 1 33 %d 1 9000\n" % (i, 18 + 4 * i, 20 + 4 * i) for i in range(4))
        busy += "".join("blast 31.5 %d.5 9\n" % (18 + 4 * i) for i in range(4))
        _f, err = run(CAM + things + stands + "next 1\n" + falls + busy + "next 30\n", rise=None)
        self.assertEqual(te.rejected(err), 0, err)
        self.assertGreater(int(re.search(r"vissprites=(\d+)", err).group(1)), 360, "more than the old limit")


if __name__ == "__main__":
    unittest.main()
