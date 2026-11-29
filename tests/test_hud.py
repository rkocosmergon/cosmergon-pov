# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the HUD (doomgeneric/pov_control.c `hud_set`, `hud_draw`; COSMERGON.md, "HUD"; capability word `hud`).

    python3 -m unittest tests.test_hud

`hud do|on|where|say <text>` puts a text on the picture: `do` and `on` top left, `where` top right, `say` bottom centre (gone after
6 s = 210 steps; blocking mode: every picture is one step, so `next 210` is 6 s). Standard library only; starts the headless binary
like tests.test_control.

Not covered: key H. The headless program has no keys (DG_GetKey is empty); the key is read only by the window program
(doomgeneric_pov.c, SDL_KEYDOWN -> POV_ControlToggleHud), which no test here can start.

Builds: the program (POV_BIN) and the program built with NO_HUD=1 (`make -f Makefile.headless NO_HUD=1`, made here when missing).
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

NOHUD_BIN = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless-nohud")
CAPS_SOURCE = os.path.join(ROOT, "doomgeneric", "pov_capabilities.txt")
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
SAY_STEPS = 210                      # 6 s at 35 steps a second
BASE = "cam 24.5 24.5 0\nnext 3\n"


def setUpModule():
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    if not os.path.exists(tc.BIN) or not os.path.exists(NOHUD_BIN):
        subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "-j4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "NO_HUD=1", "-j4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tearDownModule():
    WORK.cleanup()


def run_with(binary, data):
    if isinstance(data, str):
        data = data.encode("ascii")
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run([binary, "-iwad", tc.IWAD, "-file", MAP, "-pov-control", "-warp", "1", "1"], input=data,
                              env=tc.engine_env(out), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
        return tc.Result(proc.returncode, proc.stderr.decode("ascii", "replace"), tc.read_frames(out))


def run(data, rejected=0, binary=None):
    res = run_with(binary or tc.BIN, data)
    assert res.rc == 0, res.err
    assert res.summary[1] == rejected, res.err
    return res.frames


def box(frame, base):
    """Bounding box (x0, y0, x1, y1) in the file's pixels (640 x 400) where two pictures differ, or None."""
    xs, ys = [], []
    for y in range(tc.H):
        o = tc.HEADER + 3 * y * tc.W
        if frame[o:o + 3 * tc.W] != base[o:o + 3 * tc.W]:
            for x in range(tc.W):
                if frame[o + 3 * x:o + 3 * x + 3] != base[o + 3 * x:o + 3 * x + 3]:
                    xs.append(x)
                    ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


class Words(unittest.TestCase):
    def test_the_default_build_lists_the_word_and_the_nohud_build_does_not(self):
        words = tc.read_text(CAPS_SOURCE).split()
        self.assertIn("hud", words)
        self.assertIn("hud", tc.read_text(os.path.join(os.path.dirname(tc.BIN), "capabilities")).split())
        beside = os.path.join(ROOT, "doomgeneric", "capabilities-nohud")
        self.assertEqual(tc.read_text(beside).split(), [w for w in words if w != "hud"])

    def test_the_program_without_the_word_does_not_know_the_lines(self):
        res = run_with(NOHUD_BIN, "hud do x\nhud say y\n" + BASE)
        self.assertEqual(res.rc, 0, res.err)
        self.assertEqual(res.summary, (4, 2))
        self.assertEqual(res.frames[-1], run(BASE, binary=NOHUD_BIN)[-1])

    def test_a_program_without_a_line_is_unchanged_by_the_word(self):
        self.assertEqual(run(BASE)[-1], run(BASE, binary=NOHUD_BIN)[-1])


class Slots(unittest.TestCase):
    def shown(self, slot, text="Gathering spores"):
        base = run(BASE)[-1]
        return box(run("hud %s %s\n" % (slot, text) + BASE)[-1], base)

    def test_the_glyphs_are_light_grey_not_the_fonts_red(self):
        base = run(BASE)[-1]
        frame = run("hud do Gathering spores\n" + BASE)[-1]
        light = 0
        for y in range(0, 40):
            for x in range(0, 320):
                o = tc.HEADER + 3 * (y * tc.W + x)
                if frame[o:o + 3] != base[o:o + 3]:
                    r, g, b = frame[o], frame[o + 1], frame[o + 2]
                    self.assertLessEqual(max(r, g, b) - min(r, g, b), 12, (x, y, r, g, b))   # shadow and glyph: no red
                    light += min(r, g, b) > 120
        self.assertGreater(light, 20, "light glyph pixels")

    def test_do_is_top_left(self):
        x0, y0, x1, y1 = self.shown("do")
        self.assertLess(x0, 20)
        self.assertLess(y0, 20)
        self.assertLess(x1, 320)
        self.assertLess(y1, 40)

    def test_on_is_a_second_line_under_do(self):
        x0, y0, x1, y1 = self.shown("on")
        _a, do_y0, _b, do_y1 = self.shown("do")
        self.assertLess(x0, 20)
        self.assertGreater(y0, do_y1)

    def test_where_is_top_right_and_ends_at_the_margin(self):
        x0, y0, x1, y1 = self.shown("where", "Level 95")
        self.assertGreater(x0, 320)
        self.assertLess(y0, 20)
        self.assertGreater(x1, tc.W - 20)

    def test_say_is_bottom_centre(self):
        x0, y0, x1, y1 = self.shown("say", "Look out")
        self.assertGreater(y0, tc.H - 60)
        self.assertLess(abs((x0 + x1) / 2 - tc.W / 2), 4)

    def test_lowercase_is_drawn_as_uppercase(self):
        self.assertEqual(run("hud do abc xyz\n" + BASE)[-1], run("hud do ABC XYZ\n" + BASE)[-1])

    def test_a_character_the_font_lacks_is_a_gap(self):
        self.assertEqual(run("hud do a~b\n" + BASE)[-1], run("hud do a b\n" + BASE)[-1])

    def test_text_is_cut_to_40_characters(self):
        self.assertEqual(run("hud do " + "W" * 60 + "\n" + BASE)[-1], run("hud do " + "W" * 40 + "\n" + BASE)[-1])

    def test_the_rest_of_the_line_is_the_text_spaces_included(self):
        self.assertNotEqual(run("hud do a  b\n" + BASE)[-1], run("hud do a b\n" + BASE)[-1])
        self.assertNotEqual(run("hud do ab\n" + BASE)[-1], run("hud do a b\n" + BASE)[-1])

    def test_a_new_text_replaces_the_old_and_empty_clears(self):
        base = run(BASE)[-1]
        self.assertEqual(run("hud do first\nhud do second\n" + BASE)[-1], run("hud do second\n" + BASE)[-1])
        for slot in ("do", "on", "where", "say"):
            self.assertIsNone(box(run("hud %s text\nhud %s\n" % (slot, slot) + BASE)[-1], base), slot)
            self.assertIsNone(box(run("hud %s text\nhud %s   \n" % (slot, slot) + BASE)[-1], base), slot)


class Say(unittest.TestCase):
    def test_say_stays_6_seconds_then_is_gone(self):
        base = run(BASE + "next %d\n" % SAY_STEPS)
        got = run("hud say hello\n" + BASE + "next %d\n" % (SAY_STEPS - 5))
        self.assertIsNotNone(box(got[3 + SAY_STEPS - 10], base[0]), "still there shortly before the end")
        got = run("hud say hello\n" + BASE + "next %d\n" % (SAY_STEPS + 5))
        self.assertIsNone(box(got[-1], base[-1]), "gone after 6 s")

    def test_a_new_say_restarts_the_time(self):
        base = run(BASE)[-1]
        got = run("hud say one\nnext 150\nhud say two\nnext 150\n" + BASE)
        self.assertIsNotNone(box(got[-1], base), "300 steps after the first, 150 after the second: still shown")
        got = run("hud say one\nnext 150\nhud say two\nnext 220\n" + BASE)
        self.assertIsNone(box(got[-1], base))

    def test_the_other_elements_stay(self):
        base = run(BASE)[-1]
        got = run("hud do keep\nhud say gone\nnext %d\n" % (SAY_STEPS + 5) + BASE)
        self.assertIsNotNone(box(got[-1], base))
        self.assertLess(box(got[-1], base)[3], 40)


class BadInput(unittest.TestCase):
    def alive(self, data, rejected):
        res = run_with(tc.BIN, data + BASE)
        self.assertEqual(res.rc, 0, res.err)
        self.assertEqual(res.summary[1], rejected, res.err)
        return res.frames[-1]

    def test_a_line_of_300_characters_does_not_crash(self):
        self.alive("hud say " + "x" * 300 + "\n", rejected=1)         # longer than a line may be (255): refused as a whole
        self.alive("hud say " + "x" * 200 + "\n", rejected=0)         # a long text that fits a line: cut to 40

    def test_a_line_with_other_bytes_is_rejected_as_a_whole(self):
        base = run(BASE)[-1]
        for bad in (b"\x01", b"\xc3\xa4", b"\x7f", b"\t"):
            res = run_with(tc.BIN, b"hud do ab" + bad + b"cd\n" + BASE.encode())
            self.assertEqual(res.rc, 0, res.err)
            self.assertEqual(res.summary[1], 1, (bad, res.err))
            self.assertEqual(res.frames[-1], base, bad)

    def test_unknown_slot_and_missing_slot_are_rejected(self):
        for line in ("hud\n", "hud x text\n", "hud doo text\n", "hud  \n"):
            self.alive(line, rejected=1)

    def test_the_text_is_never_a_format_string(self):
        frame = self.alive("hud say %s%s%n%d\n", rejected=0)
        self.assertEqual(frame, run("hud say %s%s%n%d\n" + BASE)[-1])
        self.assertNotEqual(frame, run(BASE)[-1])


if __name__ == "__main__":
    unittest.main()
