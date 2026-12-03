# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the bunk's field: a bunk (`alcove`) in which a marauder stands has a see-through, crackling surface over its opening
(doomgeneric/pov_control.c, `field_update`; r_draw.c, `R_DrawFieldColumn`; pictures tools/field_art.py, lump POVFIELD of
tools/make_theme.py; COSMERGON.md, "The bunk's field").

    python3 -m unittest tests.test_field

Standard library only; starts the headless binary like tests.test_ring. POV_OLD_BIN (optional): a build of the state before the
field; a scene in which no field is drawn must give its pictures byte for byte.
"""

import os
import random
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import field_art  # noqa: E402
import field_samples  # noqa: E402
import make_map  # noqa: E402
import make_theme  # noqa: E402
import ring_samples  # noqa: E402
from tests import test_control as tc  # noqa: E402

WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
THEME = os.path.join(WORK.name, "wueste.wad")
OLD_THEME = os.path.join(WORK.name, "wueste-without-field.wad")     # a theme made before the field: no POVFIELD
LUMPS = None
OLD_BIN = os.environ.get("POV_OLD_BIN")
DIM = 32
FACE = field_samples.face_y(DIM)            # window y of the field side of the south wall; its ring row is one less
BUNK = (13, int(FACE) - 1)                  # a bunk of the south wall (window column, row)
W, H = 672, 324
STEPS_PER_PICTURE = 5                       # POV_FIELD_STEPS in pov_control.c
LOOP = STEPS_PER_PICTURE * field_art.FRAMES


def setUpModule():
    global LUMPS
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))
    LUMPS = make_theme.build_theme("wueste")
    with open(THEME, "wb") as handle:
        handle.write(make_theme.wad_bytes(LUMPS))
    with open(OLD_THEME, "wb") as handle:
        handle.write(make_theme.wad_bytes([(n, d) for n, d in LUMPS if n != "POVFIELD"]))


def tearDownModule():
    WORK.cleanup()


def marauder(x=BUNK[0] + 0.5, y=None, kind="marauder", ident=1):
    return "thing %d %s %.2f %.2f 90\n" % (ident, kind, x, FACE - 0.5 if y is None else y)


def scene(extra="", steps=1, cam=(13.5, 1.6, 270.0)):
    """What a bridge sends for a field of 32, `extra` lines, the camera `cam[1]` cells off the wall, then `steps` frames."""
    lines = "\n".join(ring_samples.control_lines(DIM)) + "\n"
    return lines + extra + "cam %.2f %.2f %.1f\nnext %d\n" % (cam[0], FACE + cam[1], cam[2], steps)


def render(lines, theme=THEME, binary=None):
    """The last frame of a run (blocking mode: a frame is a step) as bytes (the PPM file); no animation of floors."""
    cmd = tc.command(MAP) if binary is None else [binary, "-iwad", tc.IWAD, "-file", MAP, "-pov-control"]
    cmd += ["-warp", "1", "1", "-pov-size", "%dx%d" % (W, H), "-pov-rise", "0"]
    if theme:
        cmd += ["-pov-theme", theme]
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run(cmd, input=lines.encode("ascii"), env=tc.engine_env(out), stdout=subprocess.DEVNULL,
                              stderr=subprocess.PIPE, timeout=60)
        err = proc.stderr.decode("ascii", "replace")
        assert proc.returncode == 0, err
        assert "rejected=0" in err, err
        if tc.SANITIZED:
            assert not tc.sanitizer_findings(err), tc.sanitizer_findings(err)
        return bytes(tc.read_frames(out)[-1])


def points(frame):
    head = len(frame) - 3 * W * H
    return [tuple(frame[head + 3 * i:head + 3 * i + 3]) for i in range(W * H)]


def diff(a, b):
    """(count, box) of the points that differ between two frames of one size; box = (x0, y0, x1, y1) or None."""
    pa, pb = points(a), points(b)
    hit = [i for i in range(W * H) if pa[i] != pb[i]]
    if not hit:
        return 0, None
    xs, ys = [i % W for i in hit], [i // W for i in hit]
    return len(hit), (min(xs), min(ys), max(xs), max(ys))


def inside(box, outer):
    return outer[0] <= box[0] and outer[1] <= box[1] and box[2] <= outer[2] and box[3] <= outer[3]


def cyans(frame):
    """Points in one of the colours that only the field puts into a picture (its ramp and its threads)."""
    own = {field_art.COLOURS[i] for i in (*field_art.RAMP, field_art.I_THREAD, field_art.I_SPARK)}
    return sum(1 for p in points(frame) if p in own)


class Drawn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.empty = render(scene())                                              # an empty bunk
        cls.body = render(scene(marauder()))                                     # the marauder in it: the field
        cls.body_old = render(scene(marauder()), theme=OLD_THEME)                # the same without the lump: the body only
        cls.closed = render(scene("cell %d %d ring\n" % BUNK))                   # the bunk filled up: its opening is a wall
        cls.opening = diff(cls.empty, cls.closed)[1]

    def test_a_body_in_the_bunk_draws_the_field_over_its_opening(self):
        count, box = diff(self.body, self.body_old)
        self.assertGreater(count, 500, "the field is a surface, not a few points")
        self.assertTrue(inside(box, self.opening), (box, self.opening))
        self.assertGreater(cyans(self.body), 0)
        self.assertEqual(cyans(self.body_old), 0)
        self.assertEqual(cyans(self.empty), 0)

    def test_it_covers_the_opening_and_nothing_outside_it(self):
        # outside the opening the picture is the one without the field
        pa, pb, o = points(self.body), points(self.body_old), self.opening
        for i in range(W * H):
            x, y = i % W, i // W
            if not (o[0] <= x <= o[2] and o[1] <= y <= o[3]):
                self.assertEqual(pa[i], pb[i], (x, y))
        # over the whole opening: most points of it are changed (a veil, not a few threads)
        area = (o[2] - o[0] + 1) * (o[3] - o[1] + 1)
        changed = sum(1 for y in range(o[1], o[3] + 1) for x in range(o[0], o[2] + 1) if pa[y * W + x] != pb[y * W + x])
        self.assertGreater(changed, area * 0.3)

    def test_the_body_behind_it_stays_to_be_seen(self):
        # the points of the body (where it differs from the empty bunk) keep their colour for the most part
        body_only = diff(self.body_old, self.empty)
        self.assertGreater(body_only[0], 100)
        pa, pc, pe = points(self.body), points(self.body_old), points(self.empty)
        body = [i for i in range(W * H) if pc[i] != pe[i]]
        kept = sum(1 for i in body if pa[i] == pc[i])
        self.assertGreater(kept, len(body) * 0.5, "%d of %d points of the body keep their colour" % (kept, len(body)))
        # and the body is still different from the veil around it: its points are not all one colour
        self.assertGreater(len({pa[i] for i in body}), 5)

    def test_both_sides_of_the_opening_have_it(self):
        # from inside the bunk, through the field into the open (a second marauder beside the camera: its own body is not a thing)
        extra = marauder() + marauder(13.75, FACE - 0.4, ident=2)
        inner = scene(extra, cam=(13.15, -0.9, 90.0))
        new, old = render(inner), render(inner, theme=OLD_THEME)
        count, box = diff(new, old)
        self.assertGreater(count, 500)
        self.assertGreater(cyans(new), 0)
        self.assertEqual(cyans(old), 0)

    def test_from_afar_it_stays_in_the_opening(self):
        far = scene(marauder(), cam=(13.5, 3.2, 270.0))
        new, old = render(far), render(far, theme=OLD_THEME)
        wide = diff(render(scene(cam=(13.5, 3.2, 270.0))), render(scene("cell 13 %d ring\n" % BUNK[1], cam=(13.5, 3.2, 270.0))))[1]
        self.assertTrue(inside(diff(new, old)[1], wide))


class NoField(unittest.TestCase):
    """What does not draw a field: the picture is the one of a theme without the lump."""

    def same_as_without_the_lump(self, extra, **kw):
        lines = scene(extra, **kw)
        self.assertEqual(render(lines), render(lines, theme=OLD_THEME))

    def test_no_body(self):
        self.same_as_without_the_lump("")

    def test_the_body_is_gone(self):
        before = render(scene())
        self.assertEqual(render(scene(marauder() + "next\n" + "gone 1\n")), before)
        self.assertNotEqual(render(scene(marauder())), before)

    def test_the_body_stands_in_the_cell_before_the_bunk(self):
        self.same_as_without_the_lump(marauder(y=FACE + 0.5))

    def test_a_body_beside_the_bunk(self):
        self.same_as_without_the_lump(marauder(x=BUNK[0] + 1.5))       # the plain stretch of the ring between two bunks

    def test_things_of_other_kinds_in_the_bunk(self):
        for kind in ("monster", "loot", "bird", "corpse"):
            self.same_as_without_the_lump(marauder(kind=kind))

    def test_a_marauder_that_becomes_another_kind_loses_the_field(self):
        lines = scene(marauder() + "next\n" + marauder(kind="loot"))
        self.assertEqual(render(lines), render(lines, theme=OLD_THEME))

    def test_a_bunk_that_is_no_bunk(self):
        # the cell of the body is a wall, a plain ring stretch or empty ground: no bunk, no field
        for kind in ("ring", "wall", "empty"):
            self.same_as_without_the_lump("cell %d %d %s\n" % (BUNK[0], BUNK[1], kind) + marauder())

    def test_the_old_theme_draws_the_body_and_no_cyan(self):
        frame = render(scene(marauder()), theme=OLD_THEME)
        self.assertEqual(cyans(frame), 0)
        self.assertNotEqual(frame, render(scene(), theme=OLD_THEME))

    def test_without_a_theme(self):
        # the field is the theme's; the IWAD's textures have none
        frame = render(scene(marauder()), theme=None)
        self.assertNotEqual(frame, render(scene(), theme=None))
        self.assertEqual(cyans(frame), 0)

    @unittest.skipUnless(OLD_BIN, "POV_OLD_BIN: a build of the state before the field")
    def test_a_picture_without_a_field_is_the_one_of_the_build_before(self):
        for extra in ("", marauder(y=FACE + 0.5), marauder(kind="loot")):
            lines = scene(extra)
            for theme in (THEME, OLD_THEME):
                self.assertEqual(render(lines, theme=theme), render(lines, theme=theme, binary=OLD_BIN))
        # and a field-less picture of a body in a bunk: the old build ignores the lump and draws the body only
        lines = scene(marauder())
        self.assertEqual(render(lines, theme=OLD_THEME), render(lines, theme=OLD_THEME, binary=OLD_BIN))


class Crackle(unittest.TestCase):
    def test_two_phases_differ_and_only_over_the_opening(self):
        a, b = render(scene(marauder(), steps=1)), render(scene(marauder(), steps=1 + STEPS_PER_PICTURE))
        count, box = diff(a, b)
        self.assertGreater(count, 100)
        closed = render(scene("cell %d %d ring\n" % BUNK))
        self.assertTrue(inside(box, diff(render(scene()), closed)[1]))

    def test_it_is_a_loop_of_fixed_length_and_deterministic(self):
        a = render(scene(marauder(), steps=1))
        self.assertEqual(render(scene(marauder(), steps=1 + LOOP)), a)
        self.assertEqual(render(scene(marauder(), steps=1)), a)

    def test_a_picture_holds_for_five_steps(self):
        # steps s and s + 1 differ only where the clock crosses a picture: of any five steps in a row, four pairs are equal
        frames = [render(scene(marauder(), steps=s)) for s in range(1, 1 + 2 * STEPS_PER_PICTURE)]
        same = sum(1 for x, y in zip(frames, frames[1:]) if x == y)
        self.assertEqual(same, 2 * STEPS_PER_PICTURE - 1 - 2)

    def test_the_bunks_are_not_in_step(self):
        # two bunks of one wall seen alike (the camera 4 cells on): the crackle that lies on the threads' colour in the opening
        # of one, over a whole loop, is not the same sequence as that of the other (each has its own offset from its place)
        def threads(column):
            seen = []
            cam = (column + 0.5, 1.6, 270.0)
            where = diff(render(scene(cam=cam)), render(scene("cell %d %d ring\n" % (column, BUNK[1]), cam=cam)))[1]
            for step in range(1, 1 + LOOP, STEPS_PER_PICTURE):
                pts = points(render(scene(marauder(column + 0.5), steps=step, cam=cam)))
                seen.append(tuple((x, y) for y in range(where[1], where[3] + 1) for x in range(where[0], where[2] + 1)
                                  if pts[y * W + x] == field_art.COLOURS[field_art.I_THREAD]))
            return seen
        one, other = threads(BUNK[0]), threads(BUNK[0] + 4)
        self.assertEqual(len(set(one)), field_art.FRAMES, "eight pictures in a loop, all different")
        self.assertNotEqual(one, other)


class Pictures(unittest.TestCase):
    def test_a_loop_of_the_same_calm(self):
        pics = field_art.pictures()
        self.assertEqual(len(pics), field_art.FRAMES)
        self.assertEqual(pics, field_art.pictures(), "deterministic")
        shares = []
        for grid in pics:
            self.assertEqual((len(grid), len(grid[0])), (field_art.FIELD_H, field_art.FIELD_W))
            flat = [v for row in grid for v in row]
            self.assertEqual(set(flat) - {field_art.I_VEIL_A, field_art.I_VEIL_B, field_art.I_THREAD, field_art.I_SPARK}, set())
            shares.append({i: flat.count(i) / len(flat) for i in set(field_art.ALPHA)})
        for index in (field_art.I_VEIL_A, field_art.I_VEIL_B, field_art.I_THREAD):
            lo, hi = min(s[index] for s in shares), max(s[index] for s in shares)
            self.assertLess(hi - lo, 0.04, "nothing flashes: the weight of index %d is the same in every picture" % index)
        # neighbours in the loop differ (it crackles) but share most of their points (it does not jump), the last meets the first
        for k in range(field_art.FRAMES):
            a, b = pics[k], pics[(k + 1) % field_art.FRAMES]
            changed = sum(1 for ra, rb in zip(a, b) for x, y in zip(ra, rb) if x != y) / (field_art.FIELD_W * field_art.FIELD_H)
            self.assertGreater(changed, 0.01)
            self.assertLess(changed, 0.45)

    def test_the_lump_and_the_theme(self):
        lumps = dict(make_theme.build_theme("wueste"))
        data = lumps["POVFIELD"]
        self.assertEqual(len(data), 8 + 256 + 256 + 64)
        self.assertEqual(data[:4], b"POVF")
        self.assertEqual((data[4], data[5]), (1, field_art.FRAMES))
        for index, weight in field_art.ALPHA.items():
            self.assertEqual(data[8 + index], weight)
            self.assertEqual(data[8 + 256 + index], field_art.SHINE[index])
        names = [data[8 + 512 + 8 * k:8 + 520 + 8 * k].rstrip(b"\0").decode() for k in range(field_art.FRAMES)]
        self.assertEqual(names, list(field_art.NAMES))
        tex = lumps["TEXTURE1"]
        positions = [tex.find(n.encode().ljust(8, b"\0")) for n in field_art.NAMES]
        self.assertTrue(all(p > 0 for p in positions))
        self.assertEqual(sorted(positions), positions, "the textures are numbered one after the other")
        pal = make_theme.build_palette(make_theme.THEMES["wueste"])
        for index, rgb in field_art.COLOURS.items():
            self.assertEqual(tuple(pal[index]), rgb)

    def test_the_field_is_as_high_as_the_opening(self):
        with open(os.path.join(ROOT, "doomgeneric", "pov_control.c")) as handle:
            self.assertRegex(handle.read(), r"#define POV_CEIL_ALCOVE\s+%d\b" % field_art.FIELD_H)

    def test_no_new_line_and_no_new_capability(self):
        with open(os.path.join(ROOT, "doomgeneric", "pov_capabilities.txt")) as handle:
            words = handle.read().split()
        self.assertNotIn("field", words)
        self.assertNotIn("forcefield", words)
        self.assertEqual(len(words), len(set(words)))


class Robust(unittest.TestCase):
    def test_random_valid_lines_with_the_field_on(self):
        rng = random.Random(20261203)
        kinds = ["empty", "cell", "wall", "tower", "ring", "alcove", "shaftlo", "shafthi", "hole", "door", "rubble"]
        things = ["marauder", "marauder", "marauder", "loot", "monster", "bird", "corpse"]
        lines = list(ring_samples.control_lines(DIM))
        for _ in range(1500):
            r = rng.random()
            if r < 0.3:
                lines.append("cell %d %d %s" % (rng.randrange(48), rng.randrange(48), rng.choice(kinds)))
            elif r < 0.55:
                # many marauders near the south wall: bunks and their neighbours
                x, y = (rng.uniform(8, 36), rng.uniform(FACE - 1.2, FACE + 1.5)) if rng.random() < 0.7 else (rng.uniform(0, 47.9), rng.uniform(0, 47.9))
                lines.append("thing %d %s %.3f %.3f %.1f" % (rng.randrange(24), rng.choice(things), x, y, rng.uniform(0, 360)))
            elif r < 0.65:
                lines.append("gone %d" % rng.randrange(24))
            elif r < 0.72:
                lines.append("cam %.3f %.3f %.1f" % (rng.uniform(0, 47.9), rng.uniform(0, 47.9), rng.uniform(0, 360)))
            elif r < 0.75:
                lines.append("origin %d %d" % (rng.randint(-40, 40), rng.randint(-40, 40)))
            elif r < 0.78:
                lines.append("world 0 0 0 0 %d" % rng.choice((16, 32, 64)))
            elif r < 0.81:
                lines.append("daytime %d" % rng.randrange(1440))
            elif r < 0.84:
                lines.append("size %d %d" % (rng.choice((160, 320, 672, 1024)), rng.choice((100, 200, 324, 800))))
            elif r < 0.87:
                lines.append("row %d %s" % (rng.randrange(48), "".join(rng.choice(".#=TRKPQH") for _ in range(48))))
            else:
                lines.append("next %d" % rng.choice((1, 1, 3, 6, 11)))
        text = "\n".join(lines) + "\nnext\n"
        args = ["-warp", "1", "1", "-pov-theme", THEME, "-pov-rise", str(rng.choice((0, 1200)))]
        a = tc.run(text, wad=MAP, args=args, timeout=300, every=40)
        b = tc.run(text, wad=MAP, args=args, timeout=300, every=40)
        self.assertEqual(a.rc, 0, a.err[-800:])
        self.assertEqual(a.summary[1], 0, a.err[-800:])
        self.assertEqual(a.frames, b.frames)
        self.assertGreater(len(a.frames), 5)

    def test_a_bad_lump_ends_the_start_with_a_message_a_missing_picture_does_not(self):
        lumps = list(LUMPS)
        broken = [(n, d[:-1] if n == "POVFIELD" else d) for n, d in lumps]
        path = os.path.join(WORK.name, "broken.wad")
        with open(path, "wb") as handle:
            handle.write(make_theme.wad_bytes(broken))
        res = tc.run("next\n", wad=MAP, args=["-warp", "1", "1", "-pov-theme", path])
        self.assertNotEqual(res.rc, 0)
        self.assertIn("POVFIELD", res.err)
        # a texture of the pictures missing (the PNAMES entry of the last one removed from TEXTURE1 by renaming): no field, no error
        name = field_art.NAMES[-1].encode().ljust(8, b"\0")
        renamed = [(n, d.replace(name, b"POVFXXX7")) if n == "TEXTURE1" else (n, d) for n, d in lumps]
        path = os.path.join(WORK.name, "missing.wad")
        with open(path, "wb") as handle:
            handle.write(make_theme.wad_bytes(renamed))
        lines = scene(marauder())
        self.assertEqual(render(lines, theme=path), render(lines, theme=OLD_THEME))


if __name__ == "__main__":
    unittest.main()
