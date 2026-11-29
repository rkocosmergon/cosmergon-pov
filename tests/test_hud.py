# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the HUD (doomgeneric/pov_control.c `hud_panel`, POV_ControlHudOverlay; COSMERGON.md, "HUD"; capability words `hud`, `hudtext`).

    python3 -m unittest tests.test_hud

`hud where <text>` is a panel top right, `hud do <text>` the mission line bottom right (`say` replaces it for 6 s = 210 steps; blocking
mode: every picture is one step, so `next 210` is 6 s), `on` is accepted and not drawn. The pictures are true-colour PPM, 672 x 325
points here (line height 325 / 12 = 27, font cell 12 x 27, padding 8). Standard library only; starts the headless binary like
tests.test_control.

Not covered: key H. The headless program has no keys (DG_GetKey is empty); the key is read only by the window program
(doomgeneric_pov.c, SDL_KEYDOWN -> POV_ControlToggleHud), which no test here can start.

Builds: the program (POV_BIN) and the program built with NO_HUD=1 (`make -f Makefile.headless NO_HUD=1`, made here when missing).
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
import make_map  # noqa: E402
import make_theme  # noqa: E402
from tests import test_control as tc  # noqa: E402

NOHUD_BIN = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless-nohud")
CAPS_SOURCE = os.path.join(ROOT, "doomgeneric", "pov_capabilities.txt")
CONTROL_C = os.path.join(ROOT, "doomgeneric", "pov_control.c")
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
THEME = os.path.join(WORK.name, "wueste.wad")
SAY_STEPS = 210                      # 6 s at 35 steps a second
W, H, LINE, PAD, CELL_W = 672, 325, 27, 8, 12
BASE = "size 672 325\ncam 24.5 24.5 0\nnext 3\n"
DEFAULT_FG = (0xc0, 0xc8, 0xf4)
DEFAULT_BG = (0x1b, 0x1b, 0x27)


def setUpModule():
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    with open(THEME, "wb") as handle:
        handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
    if not os.path.exists(tc.BIN) or not os.path.exists(NOHUD_BIN):
        subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "-j4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "NO_HUD=1", "-j4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tearDownModule():
    WORK.cleanup()


def run_with(binary, data, args=()):
    if isinstance(data, str):
        data = data.encode("utf-8")
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run([binary, "-iwad", tc.IWAD, "-file", MAP, "-pov-control", "-warp", "1", "1", *args], input=data,
                              env=tc.engine_env(out), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
        return tc.Result(proc.returncode, proc.stderr.decode("ascii", "replace"), tc.read_frames(out))


def run(data, rejected=0, binary=None, args=()):
    res = run_with(binary or tc.BIN, data, args)
    assert res.rc == 0, res.err
    assert res.summary[1] == rejected, res.err
    return res.frames


def pixels(frame):
    """(width, height, offset of the first pixel) of a PPM."""
    m = re.match(rb"P6\n(\d+) (\d+)\n255\n", frame)
    return int(m.group(1)), int(m.group(2)), m.end()


def pixel(frame, x, y):
    w, _h, o = pixels(frame)
    i = o + 3 * (y * w + x)
    return tuple(frame[i:i + 3])


def box(frame, base):
    """Bounding box (x0, y0, x1, y1) in points where two pictures differ, or None."""
    w, h, o = pixels(frame)
    xs, ys = [], []
    for y in range(h):
        row = o + 3 * y * w
        if frame[row:row + 3 * w] != base[row:row + 3 * w]:
            for x in range(w):
                if frame[row + 3 * x:row + 3 * x + 3] != base[row + 3 * x:row + 3 * x + 3]:
                    xs.append(x)
                    ys.append(y)
    return (min(xs), min(ys), max(xs), max(ys)) if xs else None


def mix(under, over, num, den):
    return tuple((u * (den - num) + o * num + den // 2) // den for u, o in zip(under, over))


def panel_percent():
    with open(CONTROL_C, encoding="utf-8") as handle:
        return int(re.search(r"#define POV_HUD_PANEL_PERCENT\s+(\d+)", handle.read()).group(1))


def close(a, b, tol=2):
    return all(abs(p - q) <= tol for p, q in zip(a, b))


def nearest(frame, region, colour):
    """The pixel of region (x0, y0, x1, y1) nearest to colour: (distance, x, y)."""
    best = None
    for y in range(region[1], region[3] + 1):
        for x in range(region[0], region[2] + 1):
            d = max(abs(p - q) for p, q in zip(pixel(frame, x, y), colour))
            if best is None or d < best[0]:
                best = (d, x, y)
    return best


class Words(unittest.TestCase):
    def test_the_default_build_lists_the_words_and_the_nohud_build_does_not(self):
        words = tc.read_text(CAPS_SOURCE).split()
        self.assertIn("hud", words)
        self.assertIn("hudtext", words)
        listed = tc.read_text(os.path.join(os.path.dirname(tc.BIN), "capabilities")).split()
        self.assertIn("hud", listed)
        self.assertIn("hudtext", listed)
        beside = os.path.join(ROOT, "doomgeneric", "capabilities-nohud")
        self.assertEqual(tc.read_text(beside).split(), [w for w in words if w not in ("hud", "hudtext")])

    def test_the_program_without_the_word_does_not_know_the_lines(self):
        res = run_with(NOHUD_BIN, "hud do x\nhud say y\nhud rows 6\nhud do ä\n" + BASE)
        self.assertEqual(res.rc, 0, res.err)
        self.assertEqual(res.summary, (7, 4))
        self.assertEqual(res.frames[-1], run(BASE, binary=NOHUD_BIN)[-1])

    def test_a_program_without_a_line_is_unchanged_by_the_word(self):
        self.assertEqual(run(BASE)[-1], run(BASE, binary=NOHUD_BIN)[-1])
        self.assertEqual(run("cam 24.5 24.5 0\nnext 3\n")[-1], run("cam 24.5 24.5 0\nnext 3\n", binary=NOHUD_BIN)[-1])


class Panels(unittest.TestCase):
    def shown(self, slot, text="Level 95", extra=""):
        base = run(BASE)[-1]
        return box(run("hud %s %s\n%s" % (slot, text, extra) + BASE)[-1], base)

    def test_where_is_a_panel_in_the_top_right_corner_one_line_high(self):
        # "Level 95" = 8 characters: 8 * 12 + 2 * 8 = 112 wide; nothing changed left of it or below it
        self.assertEqual(self.shown("where"), (W - (8 * CELL_W + 2 * PAD), 0, W - 1, LINE - 1))

    def test_do_is_a_panel_in_the_bottom_right_corner(self):
        self.assertEqual(self.shown("do"), (W - (8 * CELL_W + 2 * PAD), H - LINE, W - 1, H - 1))

    def test_on_is_accepted_and_not_drawn(self):
        self.assertEqual(run("hud on Level 95\n" + BASE)[-1], run(BASE)[-1])      # run() asserts: nothing rejected

    def test_where_and_the_mission_do_not_touch(self):
        base = run(BASE)[-1]
        got = run("hud where aa\nhud do bb\n" + BASE)[-1]
        self.assertEqual(pixel(got, 0, 0), pixel(base, 0, 0))
        self.assertNotEqual(pixel(got, W - 1, 0), pixel(base, W - 1, 0))
        self.assertNotEqual(pixel(got, W - 1, H - 1), pixel(base, W - 1, H - 1))
        self.assertEqual(pixel(got, W - 1, H // 2), pixel(base, W - 1, H // 2))

    def test_a_text_wider_than_the_picture_is_cut_at_the_left_edge(self):
        base = run("size 160 100\nnext\n")[-1]
        got = run("hud where " + "W" * 40 + "\nsize 160 100\nnext\n")[-1]
        x0, y0, x1, _y1 = box(got, base)
        self.assertEqual((x0, y0, x1), (0, 0, 159))

    def test_the_text_is_not_uppercased(self):
        self.assertNotEqual(run("hud do abc\n" + BASE)[-1], run("hud do ABC\n" + BASE)[-1])

    def test_a_character_the_font_lacks_is_a_gap_of_one_character(self):
        self.assertEqual(run("hud do aäb\n" + BASE)[-1], run("hud do a b\n" + BASE)[-1])

    def test_the_rest_of_the_line_is_the_text_spaces_included(self):
        self.assertNotEqual(run("hud do a  b\n" + BASE)[-1], run("hud do a b\n" + BASE)[-1])
        self.assertNotEqual(run("hud do ab\n" + BASE)[-1], run("hud do a b\n" + BASE)[-1])

    def test_a_new_text_replaces_the_old_and_empty_clears(self):
        base = run(BASE)[-1]
        self.assertEqual(run("hud do first\nhud do second\n" + BASE)[-1], run("hud do second\n" + BASE)[-1])
        for slot in ("do", "where", "say"):
            self.assertIsNone(box(run("hud %s text\nhud %s\n" % (slot, slot) + BASE)[-1], base), slot)
            self.assertIsNone(box(run("hud %s text\nhud %s   \n" % (slot, slot) + BASE)[-1], base), slot)


class Say(unittest.TestCase):
    def test_say_replaces_the_mission_for_6_seconds_then_the_mission_is_back(self):
        do = "hud do collecting\n"
        base = run(BASE)[-1]
        do_box = box(run(do + BASE)[-1], base)
        say_box = box(run("hud say A marauder attacks you\n" + BASE)[-1], base)
        self.assertNotEqual(do_box[0], say_box[0])
        got = run(do + "hud say A marauder attacks you\n" + BASE + "next %d\n" % (SAY_STEPS - 10))
        self.assertEqual(box(got[-1], base), say_box, "during the 6 s the lower panel is the say's")
        got = run(do + "hud say A marauder attacks you\n" + BASE + "next %d\n" % (SAY_STEPS + 5))
        self.assertEqual(got[-1], run(do + BASE + "next %d\n" % (SAY_STEPS + 5))[-1], "after the 6 s the mission is back")

    def test_without_a_mission_nothing_is_left_after_the_say(self):
        base = run(BASE + "next %d\n" % (SAY_STEPS + 5))[-1]
        got = run("hud say hello\n" + BASE + "next %d\n" % (SAY_STEPS + 5))
        self.assertIsNone(box(got[-1], base))

    def test_a_new_say_restarts_the_time(self):
        base = run(BASE)[-1]
        got = run("hud say one\nnext 150\nhud say two\nnext 150\n" + BASE)
        self.assertIsNotNone(box(got[-1], base), "300 steps after the first, 150 after the second: still shown")
        got = run("hud say one\nnext 150\nhud say two\nnext 220\n" + BASE)
        self.assertIsNone(box(got[-1], base))

    def test_where_stays_when_the_say_ends(self):
        base = run(BASE)[-1]
        got = run("hud where keep\nhud say gone\nnext %d\n" % (SAY_STEPS + 5) + BASE)
        self.assertIsNotNone(box(got[-1], base))
        self.assertLess(box(got[-1], base)[3], LINE)


class Look(unittest.TestCase):
    def test_rows_sets_the_line_height_and_the_panel_height_follows(self):
        base = run(BASE)[-1]
        heights = {}
        for rows in (12, 6):
            b = box(run("hud rows %d\nhud where Level\n" % rows + BASE)[-1], base)
            heights[rows] = b[3] - b[1] + 1
        self.assertEqual(heights, {12: LINE, 6: 2 * LINE})
        self.assertEqual(run("hud where Level\n" + BASE)[-1], run("hud rows 12\nhud where Level\n" + BASE)[-1])

    def test_rows_outside_4_to_200_or_not_a_number_are_rejected(self):
        for line in ("hud rows 3\n", "hud rows 201\n", "hud rows x\n", "hud rows\n"):
            self.assertEqual(run(line + BASE, rejected=1)[-1], run(BASE)[-1], line)
        run("hud rows 4\nhud rows 200\n" + BASE)

    def test_colours_reach_the_picture(self):
        base = run(BASE)[-1]
        got = run("hud colours ff0000 0000ff\nhud where HHHH\n" + BASE)[-1]
        x0, y0, x1, y1 = box(got, base)
        self.assertEqual((x0, y0), (W - (4 * CELL_W + 2 * PAD), 0))
        percent = panel_percent()
        self.assertTrue(close(pixel(got, x0 + 1, 1), mix(pixel(base, x0 + 1, 1), (0, 0, 255), percent, 100)), "the panel")
        self.assertLessEqual(nearest(got, (x0, y0, x1, y1), (255, 0, 0))[0], 2, "the purest glyph point is the font colour")

    def test_a_wrong_colour_line_is_rejected(self):
        for line in ("hud colours 12345 000000\n", "hud colours gg0000 000000\n", "hud colours ff0000\n", "hud colours ff0000 00000\n",
                     "hud colours ff0000  000000\n", "hud colours\n", "hud colours ff0000 0000000\n"):
            self.assertEqual(run(line + "hud where A\n" + BASE, rejected=1)[-1], run("hud where A\n" + BASE)[-1], line)
        run("hud colours FFFFFF 000000\n" + BASE)

    def test_the_standard_colours_reach_the_picture(self):
        base = run(BASE)[-1]
        got = run("hud where HHHH\n" + BASE)[-1]
        x0, y0, x1, y1 = box(got, base)
        self.assertTrue(close(pixel(got, x0 + 1, 1), mix(pixel(base, x0 + 1, 1), DEFAULT_BG, panel_percent(), 100)))
        self.assertLessEqual(nearest(got, (x0, y0, x1, y1), DEFAULT_FG)[0], 2)

    def test_the_text_is_readable_on_the_brightest_ground(self):
        def lum(c):
            lin = [(v / 255 / 12.92) if v / 255 <= 0.03928 else (((v / 255) + 0.055) / 1.055) ** 2.4 for v in c]
            return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
        panel = mix((255, 255, 255), DEFAULT_BG, panel_percent(), 100)
        hi, lo = sorted((lum(DEFAULT_FG), lum(panel)), reverse=True)
        self.assertGreaterEqual((hi + 0.05) / (lo + 0.05), 4.5, "WCAG contrast of the text on the panel over white (%d %%)" % panel_percent())

    def test_the_look_is_the_same_in_every_theme(self):
        def purest(args):
            base = run(BASE, args=args)[-1]
            got = run("hud where HHHH\n" + BASE, args=args)[-1]
            region = box(got, base)
            return nearest(got, region, DEFAULT_FG)[0], panel_percent()
        self.assertLessEqual(purest(["-pov-theme", THEME])[0], 2)
        self.assertLessEqual(purest([])[0], 2)


class Text(unittest.TestCase):
    def test_the_two_marks_are_drawn_and_count_as_one_character(self):
        base = run(BASE)[-1]
        for mark in ("·", "—"):
            b = box(run("hud where a%sb\n" % mark + BASE)[-1], base)
            self.assertEqual(b[2] - b[0] + 1, 3 * CELL_W + 2 * PAD, mark)
            self.assertNotEqual(run("hud where a%sb\n" % mark + BASE)[-1], run("hud where a b\n" + BASE)[-1], mark)
        self.assertNotEqual(run("hud where a·b\n" + BASE)[-1], run("hud where a—b\n" + BASE)[-1])

    def test_text_is_cut_to_40_characters(self):
        base = run(BASE)[-1]
        self.assertEqual(run("hud do " + "W" * 60 + "\n" + BASE)[-1], run("hud do " + "W" * 40 + "\n" + BASE)[-1])
        self.assertEqual(run("hud do " + "·" * 45 + "\n" + BASE)[-1], run("hud do " + "·" * 40 + "\n" + BASE)[-1])
        b41 = box(run("hud do " + "W" * 41 + "\n" + BASE)[-1], base)
        self.assertEqual(b41[2] - b41[0] + 1, 40 * CELL_W + 2 * PAD)

    def test_a_line_of_300_characters_does_not_crash(self):
        res = run_with(tc.BIN, "hud say " + "x" * 300 + "\n" + BASE)       # longer than a line may be (255): refused as a whole
        self.assertEqual((res.rc, res.summary[1]), (0, 1), res.err)
        run("hud say " + "x" * 200 + "\n" + BASE)                          # fits a line: cut to 40

    def test_bytes_that_are_no_text_reject_the_whole_line(self):
        base = run(BASE)[-1]
        for bad in (b"\x01", b"\x7f", b"\t", b"\xc3", b"\xc3(", b"\xe2\x82", b"\xc0\x80", b"\xed\xa0\x80", b"\xf4\x90\x80\x80", b"\xff",
                    b"\x80", b"\xc2\x85"):
            res = run_with(tc.BIN, b"hud do ab" + bad + b"cd\n" + BASE.encode())
            self.assertEqual(res.rc, 0, res.err)
            self.assertEqual(res.summary[1], 1, (bad, res.err))
            self.assertEqual(res.frames[-1], base, bad)

    def test_valid_utf8_is_accepted(self):
        run("hud do äö € \U0001F600 · —\n" + BASE)

    def test_unknown_slot_and_missing_slot_are_rejected(self):
        for line in ("hud\n", "hud x text\n", "hud doo text\n", "hud  \n"):
            self.assertEqual(run(line + BASE, rejected=1)[-1], run(BASE)[-1], line)

    def test_the_text_is_never_a_format_string(self):
        frame = run("hud say %s%s%n%d\n" + BASE)[-1]
        self.assertNotEqual(frame, run(BASE)[-1])
        self.assertEqual(frame, run("hud say %s%s%n%d\n" + BASE)[-1])


if __name__ == "__main__":
    unittest.main()
