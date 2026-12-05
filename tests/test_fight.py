# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of walking and fighting (doomgeneric/pov_control.c `thing_look`, `shot_make`, r_things.c `R_ProjectTrace`; COSMERGON.md,
"Walking and fighting"; capability word `fight`).

    python3 -m unittest tests.test_fight

A marauder shows the six pictures of a walking cycle while its position changes; `shot <id> <angle>` makes it fire for 300 ms
(the bird: attack for 300 ms), with a small muzzle flash and a trace five points wide that a wall stops; `hit <id>` makes a marauder
show its hit for 250 ms. Standard library only; starts the headless binary like tests.test_control.

Which look is shown is proved with themes whose strips are written in another order: the picture of "look k" is that of the same
scene in a theme where look k is the first (the one a standing marauder shows), so no test relies on the program's own table.

Builds: the program (POV_BIN), the program built with NO_FIGHT=1 (`make -f Makefile.headless NO_FIGHT=1`, made here when it is
missing) and, optional, the state before this change (out/old/pov-before-fight with the theme out/old/theme-before-fight-wueste.wad,
POV_OLD_BIN, POV_OLD_THEME).
"""

import os
import random
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import figures  # noqa: E402
import make_map  # noqa: E402
import make_theme  # noqa: E402
from tests import test_control as tc  # noqa: E402

OLD_BIN = os.environ.get("POV_OLD_BIN") or os.path.join(ROOT, "out", "old", "pov-before-fight")
OLD_THEME = os.environ.get("POV_OLD_THEME") or os.path.join(ROOT, "out", "old", "theme-before-fight-wueste.wad")
NOFIGHT_BIN = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless-nofight")      # the plain build, also in a sanitized run
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
THEME = os.path.join(WORK.name, "wueste.wad")
FIRE, HIT = 11, 9                    # steps of the poses (300 ms and 250 ms at 35 steps a second)
TRACE, FLASH = 4, 4                  # steps the trace and the flash are seen (120 ms; two pictures of two steps)
BEAT, CYCLE = 5, 30                  # steps a walking picture is held; steps of the whole cycle
STAND = 14                           # steps without a move until a walker stands
LOOK = {"fire": 7, "hit": 8}
_themes = {}


def setUpModule():
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    with open(THEME, "wb") as handle:
        handle.write(wad_with_figures(figure_dir()))
    if not os.path.exists(NOFIGHT_BIN):
        subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "NO_FIGHT=1", "-j4"],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tearDownModule():
    WORK.cleanup()


def run_with(binary, theme, lines, live=False, size=None):
    args = ["-warp", "1", "1"] + (["-pov-theme", theme] if theme else []) + (["-pov-size", size] if size else [])
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run([binary, "-iwad", tc.IWAD, "-file", MAP, "-pov-control"] + args, input=lines.encode("ascii"),
                              env=tc.engine_env(out), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
        return tc.Result(proc.returncode, proc.stderr.decode("ascii", "replace"), tc.read_frames(out))


def run(lines, theme=THEME, binary=None, rejected=0, size=None):
    res = run_with(binary or tc.BIN, theme, lines, size=size)
    assert res.rc == 0, res.err
    assert res.summary[1] == rejected, res.err
    return res.frames


def figure_dir():
    """A private copy of the figure templates (the tests rewrite strips in it)."""
    directory = tempfile.mkdtemp(dir=WORK.name)
    for name in os.listdir(figures.FIGURES_DIR):
        shutil.copy(os.path.join(figures.FIGURES_DIR, name), directory)
    return directory


def wad_with_figures(directory):
    old = figures.FIGURES_DIR
    figures.FIGURES_DIR = directory
    try:
        return make_theme.wad_bytes(make_theme.build_theme("wueste"))
    finally:
        figures.FIGURES_DIR = old


def themed(kind, order):
    """A theme whose strips of `kind` are written in the order `order` (indices of the looks); cached."""
    key = (kind, tuple(order))
    if key not in _themes:
        directory = figure_dir()
        palette = make_theme.build_palette(dict(make_theme.THEMES["wueste"]))
        for d in range(8):
            path = os.path.join(directory, figures.template_name(kind, d))
            looks = figures.read_frames(path)
            figures.write_strip(path, [looks[i] for i in order], palette)
        path = os.path.join(WORK.name, "theme-%d.wad" % len(_themes))
        with open(path, "wb") as handle:
            handle.write(wad_with_figures(directory))
        _themes[key] = path
    return _themes[key]


def marauder_first(k, kind="marauder"):
    return themed(kind, [k] + [i for i in range(figures.FRAMES[kind]) if i != k])


def differing(a, b):
    """The points (x, y) where two pictures differ, in points of the engine's picture: it draws 320 x 200 and the file shows every
    point twice as wide and high (640 x 400), so a line one point wide is two pixels wide in the file (the trace is five points wide)."""
    out = set()
    for y in range(tc.H):
        o = tc.HEADER + 3 * y * tc.W
        if a[o:o + 3 * tc.W] != b[o:o + 3 * tc.W]:
            for x in range(tc.W):
                if a[o + 3 * x:o + 3 * x + 3] != b[o + 3 * x:o + 3 * x + 3]:
                    out.add((x // 2, y // 2))
    return out


def pixels_differing(a, b, w, h):
    """The points where two pictures of the size w x h (one point a pixel of the file) differ."""
    out = set()
    for y in range(h):
        o = tc.HEADER + 3 * y * w
        if a[o:o + 3 * w] != b[o:o + 3 * w]:
            out.update((x, y) for x in range(w) if a[o + 3 * x:o + 3 * x + 3] != b[o + 3 * x:o + 3 * x + 3])
    return out


def colours_at(frame, points, w):
    return {frame[tc.HEADER + 3 * (y * w + x):][:3] for x, y in points}


def colours(frame, points):
    return {frame[tc.HEADER + 3 * (2 * y * tc.W + 2 * x):][:3] for x, y in points}


# the scene: the camera 3 cells from a marauder that faces it; a position that is no boundary of a point (tests do not jitter it by more)
CAM = "cam 24.5 24.5 0\n"
X0, Y0 = 27.43, 24.5


def thing(kind="marauder", x=X0, y=Y0, angle=180, ident=1):
    return "thing %d %s %.4f %.4f %s\n" % (ident, kind, x, y, angle)


def walking(count, kind="marauder", ident=1):
    """`count` pictures of a thing that changes its position by a hair in every picture (a point does not move)."""
    return "".join(thing(kind, X0 + 0.0001 * (k % 2), Y0, ident=ident) + "next\n" for k in range(count))


# a camera that sees a shot from the side: it looks north, the marauder stands 3 cells ahead and fires east
SIDE = "cam 26.5 22.5 90\n"
SHOOTER = thing("marauder", 26.5, 25.5, 0)


def shot_run(extra_before="", ages=14, kind="marauder", line="shot 1 0\n", cam=SIDE, shooter=None, theme=THEME, binary=None):
    """The pictures of a shot: one picture standing, then `ages` pictures after the line (picture 1 + age shows `age`)."""
    shooter = shooter if shooter is not None else thing(kind, 26.5, 25.5, 0)
    return run(extra_before + cam + shooter + "next\n" + line + "next\n" * ages, theme=theme, binary=binary)


class Without(unittest.TestCase):
    """Without the word `fight` the pictures are those before: a program without it, and a theme without the new looks."""

    SCENE = (CAM + thing("marauder", 27.43, 24.5, 180, 1) + thing("corpse", 29.5, 22.5, 90, 2) + thing("bird", 27.5, 26.5, 0, 3)
             + thing("marauder", 26.5, 23.5, 45, 4) + "next\n"
             + "".join(thing("marauder", 27.43 + 0.05 * k, 24.5, 180, 1) + thing("bird", 27.5 + 0.04 * k, 26.5, 0, 3)
                     + thing("marauder", 26.5, 23.5 + 0.05 * k, 45, 4) + "cam 24.5 24.5 %d\nnext\n" % (3 * k) for k in range(40))
             + "next 40\n")

    @unittest.skipUnless(os.path.exists(OLD_BIN) and os.path.exists(OLD_THEME), "no build of the state before (out/old/)")
    def test_a_program_without_the_word_draws_what_the_old_one_drew(self):
        old = run(self.SCENE, theme=OLD_THEME, binary=OLD_BIN)
        self.assertEqual(run(self.SCENE, theme=THEME, binary=NOFIGHT_BIN), old)

    @unittest.skipUnless(os.path.exists(OLD_BIN) and os.path.exists(OLD_THEME), "no build of the state before (out/old/)")
    def test_a_theme_without_the_new_looks_is_drawn_as_before_even_with_shots(self):
        old = run(self.SCENE, theme=OLD_THEME, binary=OLD_BIN)
        extra = "shot 1 0\nhit 1\nshot 3 90\nshot 2 10\nhit 4\nnext 20\n"
        got = run(self.SCENE + extra, theme=OLD_THEME)
        self.assertEqual(got[:len(old)], old)
        self.assertEqual(got[-1], old[-1])         # nothing of the fight is seen: no pose, no flash, no trace

    @unittest.skipUnless(os.path.exists(OLD_BIN), "no build of the state before (out/old/)")
    def test_without_a_theme_nothing_of_the_fight_is_seen(self):
        old = run(self.SCENE, theme=None, binary=OLD_BIN)
        self.assertEqual(run(self.SCENE, theme=None), old)
        got = run(self.SCENE + "shot 1 0\nhit 1\nshot 3 90\nshot 2 10\nnext 20\n", theme=None)
        self.assertEqual(got[len(old) + 5], old[-1])

    def test_the_program_without_the_word_does_not_know_the_lines(self):
        res = run_with(NOFIGHT_BIN, THEME, CAM + thing() + "shot 1 0\nhit 1\nnext\n")
        self.assertEqual(res.rc, 0, res.err)
        self.assertEqual(res.summary, (5, 2))

    def test_the_word_is_listed_and_its_build_lists_without_it(self):
        words = tc.read_text(os.path.join(ROOT, "doomgeneric", "pov_capabilities.txt")).split()
        self.assertIn("fight", words)
        beside = os.path.join(ROOT, "doomgeneric", "capabilities-nofight")
        self.assertTrue(os.path.exists(beside))
        self.assertEqual(tc.read_text(beside).split(), [w for w in words if w != "fight"])


def walk_look(step, ident=1):
    """The look (1..6 of the strip) a walking marauder shows at `step` (COSMERGON.md, "Walking and fighting")."""
    return 1 + ((step + ident * 3) // BEAT) % 6


class Walking(unittest.TestCase):
    def test_a_marauder_that_moves_shows_the_cycle_and_one_that_stands_shows_one_picture(self):
        stands = run(CAM + thing() + "next 60\n")
        self.assertEqual(len(set(stands)), 1)
        moves = run(CAM + walking(64))
        self.assertEqual(moves[0], stands[0], "a thing seen first stands: it is not walking yet")
        self.assertGreaterEqual(len(set(moves)), 3, "the source art has three different pictures in its six (see COSMERGON.md)")

    def test_the_pictures_are_the_six_looks_of_the_strip_in_order_five_steps_each(self):
        moves = run(CAM + walking(70))
        want = {n: run(CAM + thing() + "next\n", theme=marauder_first(n))[-1] for n in range(1, 7)}
        for k in range(1, 70):
            step = k + 1                                       # blocking mode: the picture k is drawn at step k + 1
            self.assertEqual(moves[k], want[walk_look(step)], "picture %d" % k)

    def test_the_cycle_is_30_steps(self):
        moves = run(CAM + walking(70))
        for k in (1, 7, 11, 20, 33):
            self.assertEqual(moves[k], moves[k + CYCLE], k)

    def test_a_walker_stands_when_no_line_moves_it_for_14_steps_and_walks_again_on_the_next_move(self):
        stand = run(CAM + thing() + "next\n")[-1]
        got = run(CAM + walking(30) + "next 40\n" + thing(x=X0 + 0.0003) + "next 12\n")
        self.assertEqual(len(got), 82)
        for k in range(30 + STAND, 70):
            self.assertEqual(got[k], got[69], "it stands (picture %d): nothing changes while no line moves it" % k)
        self.assertEqual(got[69], run(CAM + thing(x=X0 + 0.0001) + "next\n")[-1], "and it stands in the idle look")
        self.assertTrue(any(got[69] != f for f in got[70:]), "a line that moves it starts the walk")
        self.assertEqual(stand, run(CAM + thing() + "next 2\n")[0])

    def test_the_marauder_turns_and_walks_in_every_direction(self):
        for angle in range(0, 360, 45):
            got = run(CAM + "".join(thing(angle=angle, x=X0 + 0.0001 * (k % 2)) + "next\n" for k in range(12)))
            self.assertGreaterEqual(len(set(got)), 2, angle)

    def test_the_other_kinds_do_not_walk(self):
        for kind in ("loot", "corpse"):
            got = run(CAM + walking(40, kind))
            self.assertEqual(len(set(got)), 1, kind)

    def test_each_marauder_keeps_its_own_phase(self):
        got = run(CAM + "".join(thing(x=X0 + 0.0001 * (k % 2), ident=1) + thing(x=X0 + 0.0001 * (k % 2), y=23.5, ident=2) + "next\n"
                                for k in range(40)))
        one = run(CAM + "".join(thing(x=X0 + 0.0001 * (k % 2), ident=1) + "next\n" for k in range(40)))
        self.assertNotEqual(walk_look(25, 1), walk_look(25, 2), "the ids 1 and 2 are a beat out of step")
        self.assertGreater(len(set(got)), len(set(one)))


DIE = 4                              # steps a picture of the dying is held (120 ms)
LOOK_DIE0 = 10


def look_picture(k):
    """The picture of a standing marauder (looking at the camera) that shows look k: the first look of a theme that has k first."""
    return run(CAM + thing() + "next\n", theme=marauder_first(k))[-1]


class Dying(unittest.TestCase):
    """`thing` with kind corpse for a marauder that was there: the four looks K..N, 120 ms each, then the corpse; backwards when it rises."""

    @classmethod
    def setUpClass(cls):
        cls.die = [look_picture(LOOK_DIE0 + n) for n in range(4)]
        cls.stand = look_picture(0)
        cls.corpse = run(CAM + thing("corpse") + "next\n")[-1]

    def fall(self, after=0):
        return run(CAM + thing() + "next\n" + thing("corpse", x=X0 + 0.0001) + "next\n" * (4 * DIE + 4 + after))

    def test_the_four_looks_come_in_order_120_ms_each_then_the_corpse(self):
        got = self.fall()
        for n in range(4):
            for age in range(DIE):
                self.assertEqual(got[1 + n * DIE + age], self.die[n], "look %d, age %d" % (n, age))
        for k in range(1 + 4 * DIE, len(got)):
            self.assertEqual(got[k], self.corpse, "picture %d: the corpse" % k)
        self.assertEqual(len({self.stand, *self.die, self.corpse}), 6, "six different pictures")

    def test_it_falls_the_way_it_faced_not_the_way_the_corpse_line_says(self):
        for angle in (0, 90, 225):
            lines = CAM + thing(angle=angle) + "next\n" + thing("corpse", angle=180) + "next\n" * (DIE + 1)
            same = CAM + thing(angle=angle) + "next\n"
            first = run(lines)[1]
            want = run(same, theme=marauder_first(LOOK_DIE0))[0]
            self.assertEqual(first, want, angle)

    def test_a_corpse_rises_with_the_four_looks_backwards_and_then_stands(self):
        got = run(CAM + thing("corpse") + "next\n" + thing(x=X0 + 0.0001) + "next\n" * (4 * DIE + 4))
        self.assertEqual(got[0], self.corpse)
        for n in range(4):
            for age in range(DIE):
                self.assertEqual(got[1 + n * DIE + age], self.die[3 - n], "look %d, age %d" % (3 - n, age))
        self.assertEqual(got[-1], self.stand)

    def test_a_corpse_line_that_repeats_does_not_restart_it(self):
        lines = CAM + thing() + "next\n" + "".join(thing("corpse", x=X0 + 0.0001 * (k % 2)) + "next\n" for k in range(4 * DIE + 4))
        self.assertEqual(run(lines)[1:4 * DIE + 4], self.fall()[1:4 * DIE + 4])

    def test_it_gets_up_again_from_where_it_is_in_falling(self):
        got = run(CAM + thing() + "next\n" + thing("corpse") + "next\n" * (DIE + 1) + thing() + "next\n" * (3 * DIE))
        self.assertEqual(got[1 + DIE], self.die[1], "second picture of the fall")
        self.assertEqual(got[2 + DIE], self.die[1], "turned back in the middle of it: the same picture, no jump")
        self.assertEqual(got[2 + DIE + DIE], self.die[0])

    def test_other_kinds_and_a_first_sight_show_no_animation(self):
        self.assertEqual(len(set(run(CAM + thing("corpse") + "next 40\n"))), 1, "a corpse seen first lies")
        for kind in ("loot",):
            got = run(CAM + thing(kind) + "next\n" + thing("corpse", x=X0 + 0.0001) + "next\n" * 12)
            self.assertEqual(len(set(got[1:])), 1, kind)

    def test_a_theme_without_the_four_looks_shows_the_corpse_at_once(self):
        old = tempfile.mkdtemp(dir=WORK.name)
        palette = make_theme.build_palette(dict(make_theme.THEMES["wueste"]))
        src = figure_dir()
        for name in os.listdir(src):
            shutil.copy(os.path.join(src, name), old)
        for d in range(8):
            path = os.path.join(old, figures.template_name("marauder", d))
            looks = figures.read_frames(path)
            figures.write_strip(path, looks[:10], palette)
        saved = figures.FRAMES["marauder"]
        figures.FRAMES["marauder"] = 10
        try:
            path = os.path.join(WORK.name, "theme-ten.wad")
            with open(path, "wb") as handle:
                old_dir, figures.FIGURES_DIR = figures.FIGURES_DIR, old
                try:
                    handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
                finally:
                    figures.FIGURES_DIR = old_dir
        finally:
            figures.FRAMES["marauder"] = saved
        got = run(CAM + thing() + "next\n" + thing("corpse", x=X0 + 0.0001) + "next\n" * 3, theme=path)
        self.assertEqual(len(set(got[2:])), 1, "no animation: the corpse from the first picture on")
        self.assertEqual(got[2], run(CAM + thing("corpse") + "next\n", theme=path)[-1])


def monster_one_look_theme():
    """A theme whose monster has the one look of before the twelve (cached)."""
    if "monster-one" not in _themes:
        directory = figure_dir()
        palette = make_theme.build_palette(dict(make_theme.THEMES["wueste"]))
        for d in range(8):
            path = os.path.join(directory, figures.template_name("monster", d))
            figures.write_strip(path, figures.read_frames(path)[:1], palette)
        saved = figures.FRAMES["monster"]
        figures.FRAMES["monster"] = 1
        try:
            path = os.path.join(WORK.name, "theme-monster-one.wad")
            with open(path, "wb") as handle:
                old_dir, figures.FIGURES_DIR = figures.FIGURES_DIR, directory
                try:
                    handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
                finally:
                    figures.FIGURES_DIR = old_dir
        finally:
            figures.FRAMES["monster"] = saved
        _themes["monster-one"] = path
    return _themes["monster-one"]


MBEAT = 8                            # steps a picture of the monster's walking cycle is held
MLOOK_ATTACK0, MLOOK_DIE0 = 5, 8


def monster_picture(k, angle=180):
    """The picture of a standing monster that shows look k of its strip of twelve (the theme where k is the first look)."""
    return run(CAM + thing("monster", angle=angle) + "next\n", theme=marauder_first(k, "monster"))[-1]


class Monster(unittest.TestCase):
    """The monster of twelve looks (cos20 #941): A idle, B..E walk, F..H attack, I..L dying; the pictures are proved with themes whose
    strips are written in another order, as the marauder's."""

    @classmethod
    def setUpClass(cls):
        cls.look = [monster_picture(k) for k in range(12)]
        cls.corpse = run(CAM + thing("corpse") + "next\n")[-1]

    def test_the_strip_has_twelve_looks_and_they_differ(self):
        self.assertEqual(figures.FRAMES["monster"], 12)
        self.assertEqual(len(set(self.look)), 12)

    def test_a_monster_that_moves_walks_through_four_looks_8_steps_each_and_one_that_stands_does_not(self):
        stands = run(CAM + thing("monster") + "next 60\n")
        self.assertEqual(len(set(stands)), 1)
        self.assertEqual(stands[0], self.look[0])
        moves = run(CAM + walking(70, "monster"))
        self.assertEqual(moves[0], self.look[0], "a thing seen first stands")
        for k in range(1, 70):
            step = k + 1
            self.assertEqual(moves[k], self.look[1 + ((step + 1 * 3) // MBEAT) % 4], "picture %d" % k)
        self.assertEqual(len({moves[k] for k in range(1, 70)}), 4)

    def test_a_walking_monster_stands_after_14_steps_without_a_move(self):
        got = run(CAM + walking(20, "monster") + "next 30\n")
        for k in range(20 + STAND, len(got)):
            self.assertEqual(got[k], self.look[0], k)

    def test_the_attack_runs_through_three_looks_in_300_ms_and_the_monster_stands_again(self):
        got = shot_run(kind="monster", ages=14, cam=CAM, shooter=thing("monster", angle=180))
        order = [self.look[MLOOK_ATTACK0 + n] for n in range(3)]
        seen = [p for p in got[1:1 + FIRE] if p in order]
        self.assertEqual(len(seen), FIRE, "the attack is shown the whole 300 ms")
        firsts = [seen.index(o) for o in order]
        self.assertEqual(firsts, sorted(firsts), "wind up, thrust, back: in order")
        self.assertEqual(len(set(seen)), 3)
        for p in got[1 + FIRE:]:
            self.assertEqual(p, self.look[0], "then it stands")

    def test_a_program_without_the_word_shows_the_monster_in_its_idle_look_only(self):
        res = run_with(NOFIGHT_BIN, THEME, CAM + walking(20, "monster") + thing("corpse") + "next 12\n")
        self.assertEqual(res.rc, 0, res.err)
        self.assertEqual(set(res.frames[:20]), {self.look[0]})

    def test_a_hit_changes_nothing_of_the_monster(self):
        got = run(CAM + thing("monster") + "next\nhit 1\n" + "next\n" * 12)
        self.assertEqual(len(set(got)), 1)

    def test_it_dies_in_four_looks_and_then_the_corpse_lies(self):
        got = run(CAM + thing("monster") + "next\n" + thing("corpse", x=X0 + 0.0001) + "next\n" * (4 * DIE + 4))
        for n in range(4):
            for age in range(DIE):
                self.assertEqual(got[1 + n * DIE + age], self.look[MLOOK_DIE0 + n], "look %d, age %d" % (n, age))
        for k in range(1 + 4 * DIE, len(got)):
            self.assertEqual(got[k], self.corpse, k)

    def test_it_falls_the_way_it_faced(self):
        for angle in (0, 90, 225):
            first = run(CAM + thing("monster", angle=angle) + "next\n" + thing("corpse", angle=180) + "next\n" * (DIE + 1))[1]
            self.assertEqual(first, monster_picture(MLOOK_DIE0, angle), angle)

    def test_a_corpse_rises_the_four_looks_backwards_and_the_monster_stands(self):
        got = run(CAM + thing("corpse") + "next\n" + thing("monster", x=X0 + 0.0001) + "next\n" * (4 * DIE + 4))
        for n in range(4):
            for age in range(DIE):
                self.assertEqual(got[1 + n * DIE + age], self.look[MLOOK_DIE0 + 3 - n], "look %d, age %d" % (3 - n, age))
        self.assertEqual(got[-1], self.look[0])

    def test_a_corpse_that_was_a_monster_does_not_rise_as_a_marauder_in_the_monsters_pictures(self):
        got = run(CAM + thing("monster") + "next\n" + thing("corpse") + "next\n" * (4 * DIE + 2) + thing() + "next\n" * (4 * DIE + 4))
        self.assertEqual(got[-1], look_picture(0), "a marauder stands (its own idle look)")
        self.assertEqual(got[-4 * DIE - 4 + 1], look_picture(LOOK_DIE0 + 3), "it rises in the marauder's pictures, not the monster's")

    def test_a_theme_with_one_look_for_the_monster_shows_nothing_new(self):
        path = monster_one_look_theme()
        got = run(CAM + walking(20, "monster") + "shot 1 0\nnext 14\n" + thing("corpse") + "next 12\n", theme=path)
        self.assertEqual(len(set(got[:34])), 1, "it walks and fights in one picture")
        self.assertEqual(len(set(got[35:])), 1, "and falls as a corpse at once")


class Shots(unittest.TestCase):
    def test_a_marauder_fires_for_300_ms_and_then_stands_again(self):
        got = shot_run(ages=16)
        stand = run(SIDE + SHOOTER + "next\n")[-1]
        fire = run(SIDE + SHOOTER + "next\n", theme=marauder_first(LOOK["fire"]))[-1]
        self.assertEqual(got[0], stand)
        self.assertNotEqual(fire, stand)
        self.assertEqual(got[1 + 6], fire, "age 6: the flash and the trace are gone, the pose is not")
        self.assertEqual(got[1 + FIRE - 1], fire, "still firing at the last step")
        self.assertEqual(got[1 + FIRE], stand, "and standing again after %d steps (300 ms)" % FIRE)
        self.assertEqual(got[1 + FIRE + 3], stand)

    def test_the_trace_is_five_points_wide_runs_to_the_end_of_its_range_and_is_seen_120_ms(self):
        got = shot_run(ages=10)
        fire = got[1 + 6]
        for age in range(TRACE):
            line = differing(got[1 + age], fire)
            first = min(x for x, _y in line)
            trace = sorted(p for p in line if p[0] >= first + 2)          # the muzzle flash is in the first points
            self.assertTrue(trace, "age %d" % age)
            cols = sorted({x for x, _y in trace})
            self.assertEqual(cols, list(range(cols[0], cols[-1] + 1)), "no gap (age %d)" % age)
            for x in cols:
                rows = sorted(y for cx, y in trace if cx == x)
                self.assertEqual(rows, list(range(rows[0], rows[0] + 5)), "five points in every column (age %d, x %d)" % (age, x))
            self.assertEqual(len(colours(got[1 + age], trace)), 1, "one colour")
            self.assertEqual(len({y for _x, y in trace}), 5, "a band across the picture")
            self.assertGreater(cols[-1], 280, "12 m: it runs to the right edge of the picture from 3 cells away")
        self.assertEqual(differing(got[1 + TRACE], fire), set(), "after 120 ms the trace is gone")
        self.assertEqual(differing(got[1 + TRACE + 1], fire), set())

    def test_the_trace_is_five_points_across_its_direction_flat_steep_and_slanted(self):
        # -pov-size 320x200: a point of the engine is a pixel of the file; the trace of a shot against the same scene without it
        up = "cam 26.5 22.5 90\n"
        cases = [("flat", SIDE, thing("marauder", 26.5, 25.5, 0), 0, "col"),
                 ("steep", up, thing("monster", 26.7, 23.6, 0), 260, "row"),
                 ("slanted", up, thing("marauder", 25.0, 25.5, 0), 30, "col")]
        for name, cam, shooter, angle, along in cases:
            got = run(cam + shooter + "next\nshot 1 %d\n" % angle + "next\n" * 10, size="320x200",
                      theme=monster_one_look_theme())      # the monster's attack look would be part of the difference
            line = pixels_differing(got[1], got[7], 320, 200)
            if name != "steep":
                first = min(x for x, _y in line)
                line = {p for p in line if p[0] >= first + 3}              # the flash is in the first points
            self.assertGreater(len(line), 100, name)
            key = (lambda p: p[0]) if along == "col" else (lambda p: p[1])
            other = (lambda p: p[1]) if along == "col" else (lambda p: p[0])
            counts = []
            for k in sorted({key(p) for p in line}):
                across = sorted(other(p) for p in line if key(p) == k)
                counts.append(len(across))
                self.assertLessEqual(len(across), 6, "%s: at most 6 (a slanted line shifts by one) at %d" % (name, k))
                self.assertEqual(across[-1] - across[0] + 1, len(across), "%s: no gap across at %d" % (name, k))
            self.assertGreaterEqual(counts.count(5), 0.9 * len(counts), "%s: five points across nearly everywhere %r" % (name, sorted(set(counts))))
            self.assertGreaterEqual(min(counts), 4, name)
            self.assertEqual(len(colours_at(got[1], line, 320)), 1, "%s: one colour" % name)

    def test_the_muzzle_flash_is_two_pictures_and_two_units_at_most(self):
        got = shot_run(ages=10)
        # The trace, five points wide, is seen for the same four steps as the flash and its first points run through the flash. So
        # the flash is measured where it changes: its two pictures (2 steps each) follow each other while the trace stands still,
        # and what changes between them is the flash. The bright tone is the trace's: it shows only where it sticks out of the band.
        half = FLASH // 2
        before, after = got[1 + half - 1], got[1 + half]
        change = differing(before, after)
        self.assertTrue(change)
        # 2 units at 3 cells (384 units) are 1.7 points of the engine's picture
        self.assertLessEqual(max(y for _x, y in change) - min(y for _x, y in change) + 1, 3)
        self.assertLessEqual(len(change), 6)
        self.assertEqual(differing(got[1], got[2]), set(), "the first picture stands for two steps")
        self.assertEqual(differing(got[1 + half], got[1 + half + 1]), set(), "and the second one for two")
        self.assertEqual(len(colours(after, change)), 1, "the dim tone")
        self.assertNotEqual(colours(before, change), colours(after, change), "two pictures (a bright one and a dim one)")
        trace = differing(got[1 + FLASH], got[1])
        self.assertTrue(colours(got[1], trace - change) and colours(after, change).isdisjoint(colours(got[1], trace - change)),
                        "the dim tone is not the trace's")

    def test_a_wall_stops_the_trace(self):
        # the marauder at 25.5 fires east; the wall (27, 25) lies on the line, and a point behind it is where the trace would go on
        cam = "cam 27.5 21.5 90\n"
        shooter = thing("marauder", 25.5, 25.5, 0)
        free = shot_run(cam=cam, shooter=shooter)
        wall = shot_run(cam=cam, shooter=shooter, extra_before="cell 27 25 wall\n")
        t_free = differing(free[1], free[1 + 6])
        t_wall = differing(wall[1], wall[1 + 6])
        self.assertTrue(t_wall)
        right = lambda pts: [p for p in pts if p[0] > 183]      # right of the wall's face (x 28 at 4 cells: 360 pixels, 180 points)
        self.assertTrue(right(t_free), "without the wall the trace runs on behind where the wall is")
        self.assertEqual(right(t_wall), [], "with it, nothing is seen behind the wall")
        self.assertTrue([p for p in t_wall if p[0] < 135], "and in front of it the trace is there")

    def test_a_wall_between_the_eye_and_the_trace_hides_it_like_it_hides_a_sprite(self):
        cam = "cam 26.5 22.5 90\n"
        shooter = thing("marauder", 24.6, 25.5, 0)
        free = shot_run(cam=cam, shooter=shooter)
        wall = shot_run(cam=cam, shooter=shooter, extra_before="cell 26 24 wall\n")
        hide = differing(run(cam + "next\n")[-1], run(cam + "cell 26 24 wall\nnext\n")[-1])
        t_free = differing(free[1], free[1 + 6])
        t_wall = differing(wall[1], wall[1 + 6])
        cols = {x for x, _y in hide}
        self.assertTrue(t_free - t_wall, "the wall hides a part of the trace")
        self.assertTrue(t_wall, "and not all of it")
        for x, y in t_free - t_wall:
            self.assertIn(x, cols, "only where the wall is: (%d, %d)" % (x, y))
        self.assertTrue(all(p in t_free for p in t_wall), "what is seen is part of what is seen without the wall")

    def test_a_marauder_in_front_of_the_trace_hides_it(self):
        cam = "cam 26.5 22.5 90\n"
        free = shot_run(cam=cam, shooter=thing("marauder", 24.6, 25.5, 0))
        front = shot_run(cam=cam, shooter=thing("marauder", 24.6, 25.5, 0) + thing("monster", 26.0, 24.0, 0, 6))
        t_free = differing(free[1], free[1 + 6])
        t_front = differing(front[1], front[1 + 6])
        self.assertTrue(t_free - t_front, "the nearer monster covers a part of the trace")
        self.assertTrue(all(p in t_free for p in t_front))

    def test_the_trace_follows_the_angle(self):
        got = [shot_run(line="shot 1 %d\n" % a)[1] for a in (0, 20, 45)]
        fire = shot_run()[1 + 6]
        lines = [differing(f, fire) for f in got]
        self.assertEqual(len({frozenset(l) for l in lines}), 3)
        ends = [max(x for x, _y in l) for l in lines]
        self.assertGreater(ends[0], ends[1], "a trace that leaves the picture's depth ends sooner on the picture")
        self.assertGreater(ends[1], ends[2])

    def test_a_hole_in_the_ground_does_not_stop_the_trace(self):
        # the gun is 40 units over the floor: a hole has the floor of the empty cell, a wall (64) is higher
        cam = "cam 27.5 21.5 90\n"
        shooter = thing("marauder", 25.5, 25.5, 0)
        hole = shot_run(cam=cam, shooter=shooter, extra_before="cell 27 25 hole\n")
        self.assertTrue([p for p in differing(hole[1], hole[1 + 6]) if p[0] > 183], "it runs on behind the hole")

    def test_a_bird_that_shoots_attacks_for_300_ms_without_flash_and_trace(self):
        every_look_the_attack = themed("bird", [4] * 5)       # the same scene: the bird shows the attack in every step
        bird = thing("bird", 26.5, 25.5, 0)
        got = shot_run(kind="bird", ages=16)
        for age in (0, 3, 8, FIRE - 1):
            want = run(SIDE + bird + "next\n" + "next\n" * (age + 1), theme=every_look_the_attack)[-1]
            self.assertEqual(got[1 + age], want, "attack at age %d" % age)
        rest = run(SIDE + bird + "next\n" + "next\n" * 16)
        self.assertNotEqual(got[1], rest[1])
        self.assertEqual(got[1 + FIRE], rest[1 + FIRE], "after 300 ms the wings beat again")
        self.assertEqual(got[1 + FIRE + 4], rest[1 + FIRE + 4])

    def test_a_monster_shows_no_flash_only_the_trace(self):
        """With the monster's one look (the attack look of the strip of twelve is tested in Monster): no pose, no flash, the trace."""
        theme = monster_one_look_theme()
        got = shot_run(kind="monster", ages=12, theme=theme)
        rest = run(SIDE + thing("monster", 26.5, 25.5, 0) + "next\n" + "next\n" * 12, theme=theme)
        for age in range(TRACE):
            line = differing(got[1 + age], rest[1 + age])
            self.assertTrue(line, age)
            cols = {x for x, _y in line}
            for x in cols:
                self.assertEqual(len([1 for cx, _y in line if cx == x]), 5, "five points wide: no flash, no thick part (age %d)" % age)
            self.assertEqual(len(colours(got[1 + age], line)), 1)
        for age in range(TRACE, 12):
            self.assertEqual(got[1 + age], rest[1 + age], age)

    def test_loot_and_corpse_take_the_lines_and_show_nothing(self):
        for kind in ("loot", "corpse"):
            got = shot_run(kind=kind, ages=8, line="shot 1 0\nhit 1\n")
            rest = run(SIDE + thing(kind, 26.5, 25.5, 0) + "next\n" + "next\n" * 8)
            self.assertEqual(got[1:], rest[1:], kind)

    def test_several_shots_at_once_and_more_than_there_is_room_for(self):
        lines = SIDE + "".join(thing("marauder", 24.0 + 0.5 * i, 25.5, 0, i) for i in range(20)) + "next\n"
        lines += "".join("shot %d %d\n" % (i, 10 * i) for i in range(20)) + "next\n" * 14
        got = run(lines)
        self.assertEqual(len(got), 15)
        self.assertNotEqual(got[1], got[-1])
        self.assertEqual(len(set(got[-3:])), 1, "everything has run out")



class Hits(unittest.TestCase):
    def test_a_marauder_that_is_hit_shows_the_hit_for_250_ms(self):
        got = run(SIDE + SHOOTER + "next\nhit 1\n" + "next\n" * 14)
        stand = got[0]
        hit = run(SIDE + SHOOTER + "next\n", theme=marauder_first(LOOK["hit"]))[-1]
        self.assertNotEqual(hit, stand)
        for age in range(HIT):
            self.assertEqual(got[1 + age], hit, age)
        for age in range(HIT, 14):
            self.assertEqual(got[1 + age], stand, age)

    def test_the_last_line_decides_the_pose(self):
        hit = run(SIDE + SHOOTER + "next\n", theme=marauder_first(LOOK["hit"]))[-1]
        fire = run(SIDE + SHOOTER + "next\n", theme=marauder_first(LOOK["fire"]))[-1]
        got = run(SIDE + SHOOTER + "next\nshot 1 0\nnext 2\nhit 1\nnext 10\n")
        self.assertEqual(got[3 + 2], hit, "age 2 of the hit is age 4 of the shot: its flash and trace are gone")
        self.assertEqual(got[3 + HIT - 1], hit)
        self.assertNotEqual(got[3 + HIT], hit, "250 ms from the hit line, not from the shot")
        got = run(SIDE + SHOOTER + "next\nhit 1\nnext 2\nshot 1 0\nnext 14\n")
        self.assertEqual(got[3 + 6], fire)
        self.assertEqual(got[3 + FIRE], got[0], "300 ms from the shot line")

    def test_the_other_kinds_show_no_new_pose_when_hit(self):
        for kind in ("bird", "monster", "loot", "corpse"):
            got = run(SIDE + thing(kind, 26.5, 25.5, 0) + "next\nhit 1\n" + "next\n" * 10)
            rest = run(SIDE + thing(kind, 26.5, 25.5, 0) + "next\n" + "next\n" * 10)
            self.assertEqual(got, rest, kind)

    def test_a_marauder_that_walks_fires_and_walks_on(self):
        lines = CAM + walking(12) + "shot 1 180\n" + "".join(thing(x=X0 + 0.0001 * (k % 2)) + "next\n" for k in range(12, 40))
        got = run(lines)
        fire = run(CAM + thing() + "next\n", theme=marauder_first(LOOK["fire"]))[-1]
        for age in range(6, FIRE):
            self.assertEqual(got[12 + age], fire, "it fires and does not walk: age %d" % age)
        walk_on = got[12 + FIRE:]
        self.assertNotIn(fire, walk_on, "the pose is over")
        self.assertGreaterEqual(len(set(walk_on)), 3, "and it walks again after the pose (17 frames: three or four pictures)")


class Lines(unittest.TestCase):
    BAD = ("shot", "shot 1", "shot 1 0 0", "shot 256 0", "shot -1 0", "shot x 0", "shot 1.5 0", "shot 1 nan", "shot 1 1e99",
           "shot 1 abc", "shot 1 1000001", "shot 1 -1000001", "shot 77 0", "SHOT 1 0", "hit", "hit 1 2", "hit 256", "hit -1",
           "hit x", "hit 1.5", "hit 77", "HIT 1")

    def test_wrong_lines_are_rejected_counted_and_change_nothing(self):
        good = SIDE + SHOOTER + "next\nshot 1 0\nnext 3\n"
        want = run(good)
        for line in self.BAD:
            got = run_with(tc.BIN, THEME, SIDE + SHOOTER + "next\n" + line + "\nshot 1 0\nnext 3\n")
            self.assertEqual(got.rc, 0, line)
            self.assertEqual(got.summary, (len((SIDE + SHOOTER).splitlines()) + 4, 1), line)
            self.assertEqual(got.frames[1:], want[1:], line)

    def test_an_id_that_is_gone_is_unknown(self):
        res = run_with(tc.BIN, THEME, SIDE + SHOOTER + "next\ngone 1\nshot 1 0\nhit 1\nnext\n")
        self.assertEqual(res.summary[1], 2)

    def test_the_angle_has_the_limits_of_a_thing(self):
        for angle in ("0", "90", "-45", "359.999", "720", "1000000", "-1000000", "0.5", "1e5"):
            res = run_with(tc.BIN, THEME, SIDE + SHOOTER + "next\nshot 1 %s\nnext\n" % angle)
            self.assertEqual(res.summary[1], 0, angle)

    def test_a_shot_from_every_angle_and_place_does_not_crash(self):
        rng = random.Random(5)
        lines = [SIDE.strip()]
        for i in range(60):
            lines.append("thing %d marauder %.3f %.3f %d" % (i, rng.uniform(0, 47.99), rng.uniform(0, 47.99), rng.randrange(360)))
        for _ in range(400):
            lines.append("shot %d %.2f" % (rng.randrange(60), rng.uniform(-720, 720)))
            if rng.random() < 0.3:
                lines.append("cell %d %d %s" % (rng.randrange(48), rng.randrange(48), rng.choice(["wall", "tower", "cell", "empty", "hole"])))
            if rng.random() < 0.2:
                lines.append("hit %d" % rng.randrange(60))
            lines.append("next")
        res = run_with(tc.BIN, THEME, "\n".join(lines) + "\n")
        self.assertEqual(res.rc, 0, res.err[-400:])
        self.assertEqual(res.summary[1], 0)
        self.assertEqual(len(res.frames), 400)


class Live(unittest.TestCase):
    """Live mode: a shot costs pictures only while it is seen; a marauder that stands costs none."""

    def test_pictures_are_drawn_while_a_shot_is_seen_and_then_not_at_all(self):
        with tempfile.TemporaryDirectory() as out:
            proc = subprocess.Popen(tc.command(MAP, ["-warp", "1", "1", "-pov-theme", THEME]), stdin=subprocess.PIPE,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=tc.engine_env(out, live=True, every=1))
            holder = []
            reader = threading.Thread(target=lambda: holder.append(proc.stderr.read()))
            reader.start()

            def count():
                return len([n for n in os.listdir(out) if n.endswith(".ppm")])
            try:
                time.sleep(0.5)
                proc.stdin.write((SIDE + SHOOTER).encode("ascii"))
                proc.stdin.flush()
                time.sleep(1.0)
                before = count()
                proc.stdin.write(b"shot 1 0\n")
                proc.stdin.flush()
                time.sleep(0.8)
                during = count()
                time.sleep(2.5)
                later = count()
                time.sleep(1.0)
                last = count()
            finally:
                proc.stdin.close()
            rc = proc.wait(timeout=30)
            reader.join()
            proc.stderr.close()
            err = holder[0].decode()
        self.assertEqual(rc, 0, err)
        self.assertGreaterEqual(during - before, 3, "the pose and the end of the trace and the flash are pictures")
        self.assertLess(during - before, 14, "but not a picture a step")
        self.assertLessEqual(last - later, 1, "a marauder that stands again costs nothing (the clouds move a picture every 2 s)")

    def test_the_dying_is_drawn_without_a_new_line_and_costs_nothing_after_it(self):
        with tempfile.TemporaryDirectory() as out:
            proc = subprocess.Popen(tc.command(MAP, ["-warp", "1", "1", "-pov-theme", THEME]), stdin=subprocess.PIPE,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, env=tc.engine_env(out, live=True, every=1))
            holder = []
            reader = threading.Thread(target=lambda: holder.append(proc.stderr.read()))
            reader.start()

            def count():
                return len([n for n in os.listdir(out) if n.endswith(".ppm")])
            try:
                time.sleep(0.5)
                proc.stdin.write((CAM + thing()).encode("ascii"))
                proc.stdin.flush()
                time.sleep(1.0)
                before = count()
                proc.stdin.write(thing("corpse", x=X0).encode("ascii"))       # one line only
                proc.stdin.flush()
                time.sleep(0.8)
                during = count()
                time.sleep(2.5)
                later = count()
                time.sleep(1.0)
                last = count()
            finally:
                proc.stdin.close()
            rc = proc.wait(timeout=30)
            reader.join()
            proc.stderr.close()
            err = holder[0].decode()
        self.assertEqual(rc, 0, err)
        self.assertGreaterEqual(during - before, 4, "the four looks and the corpse are pictures, without another line")
        self.assertLessEqual(last - later, 1, "a corpse that lies costs nothing (the clouds move a picture every 2 s)")


if __name__ == "__main__":
    unittest.main()
