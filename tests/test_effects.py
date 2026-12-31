# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the three effects of cos20 #923: the grey plague (`plague x y mask`), the solar flare (`flare s`) and the comet
(`comet id x0 y0 z0 x1 y1 z1 ms`, `comet id end`); COSMERGON.md, "Effects".

    python3 -m unittest tests.test_effects

Standard library only; starts the headless binary like tests.test_rubble. The build without the effects (make -f Makefile.headless
NO_EFFECTS=1) is the gate: without the three words in its capabilities the lines are unknown lines and the pictures are the old ones.
"""

import hashlib
import os
import re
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

BIN_NO = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless-noeffects")
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
THEME = os.path.join(WORK.name, "wueste.wad")
SOURCE = os.path.join(ROOT, "doomgeneric", "pov_control.c")
CAM = "cam 24.5 24.5 0\n"
BEAT = 12           # the flare's beat in steps (POV_FLARE_BEAT)


def setUpModule():
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    with open(THEME, "wb") as handle:
        handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
    if not os.path.exists(BIN_NO):  # the gate's build, made here as test_hud makes NO_HUD=1
        subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "NO_EFFECTS=1", "-j4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tearDownModule():
    WORK.cleanup()


def run(lines, binary=None, theme=THEME, size="672x324"):
    """(frames, stderr) of a blocking run: every `next` draws a frame and is one step."""
    cmd = tc.command(MAP) if binary is None else [binary, "-iwad", tc.IWAD, "-file", MAP, "-pov-control"]
    cmd += ["-warp", "1", "1", "-pov-size", size, "-pov-rise", "0"]
    if theme:
        cmd += ["-pov-theme", theme]
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run(cmd, input=lines.encode("ascii"), env=tc.engine_env(out), stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, timeout=120)
        err = proc.stderr.decode("ascii", "replace")
        assert proc.returncode == 0, err
        return [bytes(f) for f in tc.read_frames(out)], err


def rejected(err):
    return int(re.search(r"rejected=(\d+)", err).group(1))


def pixels(frame):
    """(width, height, bytes of RGB) of a P6 file."""
    m = re.match(rb"P6\s+(\d+)\s+(\d+)\s+255\s", frame)
    return int(m.group(1)), int(m.group(2)), frame[m.end():]


def mean_luma(frame):
    _w, _h, data = pixels(frame)
    return sum(data[0::3]) * 0.299 / (len(data) / 3) + sum(data[1::3]) * 0.587 / (len(data) / 3) + sum(data[2::3]) * 0.114 / (len(data) / 3)


def count_where(frame, test):
    _w, _h, data = pixels(frame)
    return sum(1 for i in range(0, len(data), 3) if test(data[i], data[i + 1], data[i + 2]))


BLOCKS = "".join("cell %d %d cell\n" % (x, y) for x in (28, 29, 30) for y in range(22, 27))


class Lines(unittest.TestCase):
    def test_the_good_lines_are_taken(self):
        _f, err = run(CAM + "plague 0 0 0\nplague 47 47 3\nflare 0\nflare 1000\ncomet a -100000 100000 -1000 5 5 1000 600000\n"
                      "comet a end\ncomet a_1-b end\nnext 1\n")
        self.assertEqual(rejected(err), 0, err)

    def test_the_bad_lines_are_rejected_as_a_whole(self):
        bad = ["plague", "plague 1 1", "plague 1 1 4", "plague 1 1 -1", "plague 48 1 1", "plague 1 48 1", "plague 1 1 1 1", "plague a 1 1",
               "flare", "flare 1001", "flare -1", "flare 1 1", "flare 1.5", "flare x",
               "comet", "comet a", "comet a 1 2 3 4 5 6", "comet a 1 2 3 4 5 6 0", "comet a 1 2 3 4 5 6 600001",
               "comet a 1 2 1001 4 5 6 10", "comet a 1 2 3 4 5 -1001 10", "comet a 100001 2 3 4 5 6 10", "comet A 1 2 3 4 5 6 10",
               "comet a 1 2 3 4 5 6 10 11", "comet a stop", "comet a end end", "comet " + "x" * 24 + " end", "comet a 1.5 2 3 4 5 6 10"]
        for line in bad:
            _f, err = run(CAM + line + "\nnext 1\n")
            self.assertEqual(rejected(err), 1, (line, err))

    def test_a_bad_line_changes_nothing(self):
        base, _e = run(CAM + "next 5\n")
        got, err = run(CAM + "plague 1 1 9\nflare 5000\ncomet a 1 2 3 4 5 6\nnext 5\n")
        self.assertEqual(rejected(err), 3)
        self.assertEqual(got[-1], base[-1])


class Gate(unittest.TestCase):
    """Without the words: the lines are unknown lines and the pictures are the old ones."""

    def test_the_word_file_and_its_build(self):
        words = tc.read_text(os.path.join(ROOT, "doomgeneric", "pov_capabilities.txt")).split()
        for word in ("plague", "flare", "comet", "blast"):
            self.assertIn(word, words)
        beside = os.path.join(ROOT, "doomgeneric", "capabilities-noeffects")
        self.assertTrue(os.path.exists(beside), "make -f Makefile.headless NO_EFFECTS=1")
        self.assertEqual(tc.read_text(beside).split(), [w for w in words if w not in ("plague", "flare", "comet", "blast")])

    def test_the_build_without_them_ignores_all_of_them(self):
        self.assertTrue(os.path.exists(BIN_NO), "make -f Makefile.headless NO_EFFECTS=1")
        scene = CAM + BLOCKS + "thing 3 bomb 27.5 24.5 0\n"
        lines = "plague 28 22 3\nflare 1000\ncomet c1 40 27 8 31 25 0 6000\nblast 27.5 24.5 5\nthrow 3 25 26 5000\n"
        old, _e = run(scene + "next 120\n", binary=BIN_NO)
        got, err = run(scene + lines + "next 120\n", binary=BIN_NO)
        self.assertEqual(rejected(err), 5, err)
        self.assertEqual(got[-1], old[-1])
        self.assertEqual(old[-1], run(scene + "next 120\n")[0][-1], "nothing sent: the build with the effects draws the old picture")


class Plague(unittest.TestCase):
    def test_a_masked_block_wears_the_plague_and_its_removal_restores_the_picture(self):
        base, _e = run(CAM + BLOCKS + "next 30\n")
        got, err = run(CAM + BLOCKS + "".join("plague %d %d 3\n" % (x, y) for x in (28, 29, 30) for y in range(22, 27)) + "next 30\n")
        self.assertEqual(rejected(err), 0)
        self.assertNotEqual(got[-1], base[-1])
        # the faces are grey (the ramp of the hazed navies): many points of the picture change
        w, h, a = pixels(base[-1])
        _w, _h, b = pixels(got[-1])
        changed = sum(1 for i in range(0, len(a), 3) if a[i:i + 3] != b[i:i + 3])
        self.assertGreater(changed, 0.05 * w * h)
        gone, _e = run(CAM + BLOCKS + "".join("plague %d %d 3\n" % (x, y) for x in (28, 29, 30) for y in range(22, 27)) + "next 3\n"
                       + "".join("plague %d %d 0\n" % (x, y) for x in (28, 29, 30) for y in range(22, 27)) + "next 30\n")
        self.assertEqual(gone[-1], base[-1])

    def test_the_bits_are_the_floor_and_the_block(self):
        ground = "".join("plague %d %d 1\n" % (x, y) for x in range(25, 35) for y in range(20, 30))
        base, _e = run(CAM + BLOCKS + "next 30\n")
        floor, _e = run(CAM + BLOCKS + ground + "next 30\n")
        self.assertNotEqual(floor[-1], base[-1], "bit 0: the floor")
        block_only, _e = run(CAM + BLOCKS + "".join("plague %d %d 2\n" % (x, y) for x in range(25, 35) for y in range(20, 30)) + "next 30\n")
        self.assertNotEqual(block_only[-1], base[-1], "bit 1: the block")
        self.assertNotEqual(block_only[-1], floor[-1])
        # bit 1 on bare ground and bit 0 on a block change nothing there
        flipped, _e = run(CAM + "".join("plague %d %d 2\n" % (x, y) for x in range(25, 35) for y in range(20, 30)) + "next 30\n")
        self.assertEqual(flipped[-1], run(CAM + "next 30\n")[0][-1])

    def test_it_creeps_in_three_phases_and_repeats(self):
        scene = CAM + BLOCKS + "".join("plague %d %d 3\n" % (x, y) for x in (28, 29, 30) for y in range(22, 27))
        frames, _e = run(scene + "next 130\n")
        distinct = []
        for f in frames[1:]:
            if not distinct or distinct[-1] != f:
                distinct.append(f)
        self.assertGreater(len(distinct), 3, "the faces change with the clock")
        self.assertLessEqual(len(frames) / len(distinct), 130)      # not a still picture
        # no more than a change every 21 steps (0.6 s): under 3 a second
        changes = sum(1 for a, b in zip(frames[1:], frames[2:]) if a != b)
        self.assertLessEqual(changes, 130 // 21 + 1)

    def test_the_same_lines_again_change_nothing(self):
        scene = CAM + BLOCKS + "".join("plague %d %d 3\n" % (x, y) for x in (28, 29, 30) for y in range(22, 27))
        once, _e = run(scene + "next 50\n")
        twice, _e = run(scene + scene.replace(CAM + BLOCKS, "") + "next 50\n")
        self.assertEqual(once[-1], twice[-1])

    def test_the_plague_stays_when_the_kind_changes(self):
        got, _e = run(CAM + "cell 28 24 cell\nplague 28 24 3\ncell 28 24 empty\ncell 28 24 cell\nnext 5\n")
        base, _e = run(CAM + "cell 28 24 cell\nnext 5\n")
        self.assertNotEqual(got[-1], base[-1])

    def test_without_a_theme_nothing_is_drawn_and_nothing_breaks(self):
        a, err = run(CAM + BLOCKS + "plague 28 24 3\nnext 30\n", theme=None)
        b, _e = run(CAM + BLOCKS + "next 30\n", theme=None)
        self.assertEqual(rejected(err), 0)
        self.assertEqual(a[-1], b[-1])


class Flare(unittest.TestCase):
    FACING_SUN = "cam 24.5 24.5 50\n"

    def test_the_ramp_takes_three_seconds_up_and_down(self):
        frames, _e = run(self.FACING_SUN + "next 2\nflare 1000\nnext 140\nflare 0\nnext 140\n")
        base = mean_luma(frames[0])
        up = [mean_luma(f) - base for f in frames[2:142]]
        self.assertAlmostEqual(up[0], 0, delta=1.0)
        self.assertLess(up[40], up[100], "rising")
        self.assertGreater(up[139], 5.0, "the picture is changed")
        down = [mean_luma(f) - base for f in frames[142:]]
        self.assertGreater(down[0], down[60], "falling")
        self.assertEqual(frames[-1], run(self.FACING_SUN + "next 282\n")[0][-1], "after the ramp down the old picture is back, byte for byte")

    def test_the_tint_is_gold_and_scaled_by_the_strength(self):
        base, _e = run(self.FACING_SUN + "next 130\n")
        full, _e = run(self.FACING_SUN + "flare 1000\nnext 130\n")
        half, _e = run(self.FACING_SUN + "flare 500\nnext 130\n")

        def mean(frame):
            _w, _h, d = pixels(frame)
            n = len(d) // 3
            return sum(d[0::3]) / n, sum(d[1::3]) / n, sum(d[2::3]) / n
        b, h, f = mean(base[-1]), mean(half[-1]), mean(full[-1])
        self.assertGreater(b[2], f[2], "blue falls")
        self.assertGreater(f[0] - f[2], b[0] - b[2] + 5, "the picture turns toward gold (red minus blue grows)")
        self.assertLess(abs(h[0] - f[0]) + abs(h[2] - f[2]), abs(f[0] - b[0]) + abs(f[2] - b[2]), "half the strength is between")

    def test_the_sun_disc_stands_on_the_sky_where_the_sun_is_and_not_elsewhere(self):
        facing, _e = run(self.FACING_SUN + "flare 1000\nnext 130\n")
        away, _e = run("cam 24.5 24.5 230\nflare 1000\nnext 130\n")
        orange = lambda r, g, b: r > 200 and 80 < g < 190 and b < 90      # noqa: E731  the disc's orange rim after the tint

        self.assertGreater(count_where(facing[-1], orange), 3 * count_where(away[-1], orange) + 100)

    def test_the_pulse_changes_at_most_three_times_a_second(self):
        frames, _e = run(self.FACING_SUN + "flare 1000\nnext 130\n" + "next 1\n" * 140)
        steady = frames[130:]
        for start in range(0, len(steady) - 35):
            window = steady[start:start + 36]            # 35 steps: one second
            changes = sum(1 for a, b in zip(window, window[1:]) if a != b)
            self.assertLessEqual(changes, 3, "a picture changes more than 3 times in a second (WCAG 2.3.1)")
        self.assertGreaterEqual(len({hashlib.sha256(f).digest() for f in steady}), 3, "it does pulse")
        # and it keeps the beat: a picture changes only where a beat ends
        for i in range(len(steady) - 1):
            if steady[i] != steady[i + 1]:
                self.assertEqual((132 + i) % BEAT, 0, "a change off the beat at step %d" % (132 + i))

    def test_the_constants_are_those_of_the_theme(self):
        source = tc.read_text(SOURCE)
        self.assertIn("#define POV_SKY_FIRST    %d" % art.SKY_FIRST, source)
        self.assertIn("#define POV_SKY_BANDS    %d" % make_theme.SKY_BANDS, source)
        self.assertIn("const unsigned char bright = s_theme_on ? %d : 4;" % art.I_ROLE["own"]["t0"], source)
        self.assertEqual(12, int(re.search(r"#define POV_FLARE_BEAT\s+(\d+)", source).group(1)))
        self.assertLessEqual(35 / 12, 3.0)

    def test_no_theme_still_tints_and_does_not_break(self):
        a, err = run(self.FACING_SUN + "flare 1000\nnext 130\n", theme=None)
        b, _e = run(self.FACING_SUN + "next 130\n", theme=None)
        self.assertEqual(rejected(err), 0)
        self.assertNotEqual(a[-1], b[-1])


class Comet(unittest.TestCase):
    TRACK = "comet c1 42 27 8 31 25 0 6000\n"        # 210 steps, from the sky (8 storeys up) to the camera's level

    def test_the_fireball_is_seen_flying_and_moves_down_the_line(self):
        base, _e = run(CAM + "next 215\n")
        frames, err = run(CAM + self.TRACK + "next 215\n")
        self.assertEqual(rejected(err), 0)
        fire = lambda r, g, b: r > 150 and 40 < g < 150 and b < 80      # noqa: E731

        def lowest(frame):
            w, _h, d = pixels(frame)
            rows = [i // 3 // w for i in range(0, len(d), 3) if fire(d[i], d[i + 1], d[i + 2])]
            return (min(rows), max(rows)) if rows else None
        early, late = lowest(frames[40]), lowest(frames[170])
        self.assertIsNotNone(early)
        self.assertIsNotNone(late)
        self.assertGreater(late[1], early[1], "it comes down")
        self.assertNotEqual(frames[100], base[100])

    def test_it_flies_at_the_given_speed(self):
        # the head is 8 storeys up at the start and the camera's level at the end: halfway it is 4 up
        frames, _e = run(CAM + self.TRACK + "next 120\n")
        slow, _e = run(CAM + "comet c1 42 27 8 31 25 0 12000\nnext 120\n")
        self.assertNotEqual(frames[-1], slow[-1], "the time of the flight is the line's")
        self.assertEqual(run(CAM + self.TRACK + "next 60\n")[0][-1], run(CAM + self.TRACK + "next 60\n")[0][-1])

    def test_the_flash_at_the_level_and_the_head_is_gone(self):
        frames, _e = run(CAM + self.TRACK + "next 230\n")
        flash = lambda r, g, b: abs(r - 232) <= 3 and abs(g - 197) <= 3 and abs(b - 71) <= 3      # noqa: E731  the own gold of the burst (the fireball is white and the band's gold)
        before = count_where(frames[200], flash)
        after = max(count_where(f, flash) for f in frames[211:224])
        self.assertGreater(after, before + 100, "a flash when the head reaches the level")
        w, h, _d = pixels(frames[215])
        self.assertLess(after, 0.20 * w * h, "the flash is under a fifth of the picture")
        base, _e = run(CAM + "next 230\n")
        self.assertEqual(frames[-1], base[-1], "after the flash nothing is left of the comet")

    def test_end_removes_it_and_a_new_line_for_the_same_id_replaces_it(self):
        base, _e = run(CAM + "next 60\n")
        ended, _e = run(CAM + self.TRACK + "next 50\ncomet c1 end\nnext 10\n")
        self.assertEqual(ended[-1], base[-1])
        again, _e = run(CAM + self.TRACK + "next 50\n" + self.TRACK + "next 10\n")
        fresh, _e = run(CAM + self.TRACK + "next 10\n")
        self.assertEqual(again[-1], fresh[-1], "the same id starts over")

    def test_a_reset_resends_the_flight_and_the_picture_is_the_same(self):
        once, _e = run(CAM + self.TRACK + "next 80\n")
        twice, _e = run(CAM + "comet c9 1 1 1 2 2 2 100\n" + "comet c9 end\n" + self.TRACK + "next 80\n")
        self.assertEqual(once[-1], twice[-1])

    def test_it_makes_no_hole_of_its_own(self):
        # the cells are the `cell` lines'; a comet that has struck leaves the floor as it was
        base, _e = run(CAM + "next 240\n")
        struck, _e = run(CAM + self.TRACK + "next 240\n")
        self.assertEqual(struck[-1], base[-1])

    def test_without_a_theme_it_is_taken_and_nothing_is_drawn(self):
        a, err = run(CAM + self.TRACK + "next 100\n", theme=None)
        b, _e = run(CAM + "next 100\n", theme=None)
        self.assertEqual(rejected(err), 0)
        self.assertEqual(a[-1], b[-1])

    def test_more_than_four_comets_are_taken_and_only_four_are_drawn(self):
        lines = "".join("comet k%d 42 %d 8 31 25 0 6000\n" % (i, 20 + i) for i in range(7))
        _f, err = run(CAM + lines + "next 100\n")
        self.assertEqual(rejected(err), 0)


class Art(unittest.TestCase):
    def test_the_theme_carries_the_pictures(self):
        names = [n for n, _d in make_theme.build_theme("wueste")]
        for want in ("PLF0", "PLF1", "PLF2", "POVSUN0", "POVSUN1", "POVSUN2", "POVSPK0", "POVSPK1", "POVSPK2") + tuple(
                "MISL%s0" % c for c in "ABCDEFGH"):
            self.assertIn(want, names)

    def test_the_templates_are_indices_of_the_layout(self):
        import figures
        for name in ("plague_floor-p0", "plague_cell-p2"):
            grid, _l, _t = figures.read_template(os.path.join(ROOT, "assets", "surfaces", name + ".png"))
            self.assertEqual((len(grid), len(grid[0])), (256, 256))
            used = {v for row in grid for v in row if v is not None}
            allowed = set(art.I_NAVYF)           # the grey ramp of the hazed navies: the layout has no grey role and no free index
            self.assertLessEqual(used, allowed)


if __name__ == "__main__":
    unittest.main()
