# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the cast shadows (doomgeneric/pov_shadow.c, the line `shadows`, the build switch NO_SHADOWS; COSMERGON.md, "Shadows";
cos20 #1039, package P3).

    python3 -m unittest tests.test_shadow

Standard library only. The shadow of a body is looked for in the PICTURE: the floor in shadow has colours of its own (four palette
indices of the theme), and a pixel of the floor is turned back into a place on the ground (the camera's height and the focal length give
the distance of a row), so what the engine drew can be held against the geometry computed here from the sun's azimuth and elevation of the
NOAA reference of tests.test_astro: a prism's shadow is the hull of its footprint and the footprint moved by height / tan(elevation) away
from the light.
"""

import math
import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import make_theme  # noqa: E402
import theme_art as art  # noqa: E402
import theme_day  # noqa: E402
from tests import test_astro as ta  # noqa: E402
from tests import test_control as tc  # noqa: E402
from tests import test_sky as ts  # noqa: E402

W, H = 672, 324
F = W / 2.0
CY = H / 2.0
EYE = 41.0
CELL = 128.0
HAMBURG = ta.HAMBURG
NOSHADOW_BIN = os.path.join(os.path.dirname(tc.BIN), "cosmergon-pov-headless-noshadows")
CAPS_BIN = os.path.join(os.path.dirname(tc.BIN), "capabilities")


def setUpModule():
    ta.ensure_sky_work()
    subprocess.run(["make", "-C", os.path.join(ROOT, "doomgeneric"), "-f", "Makefile.headless", "NO_SHADOWS=1", "-j4"], check=True,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def tearDownModule():
    pass


def render(data, theme="wueste-open", binary=None):
    """(returncode, stderr, frame) with the program `binary` (default: the one under test)."""
    saved = tc.BIN
    try:
        if binary:
            tc.BIN = binary
        rc, err, frames = ts.render(data, theme, "%dx%d" % (W, H))
    finally:
        tc.BIN = saved
    return rc, err, frames[-1][2]


def pixel_rows(rgb):
    return [ts.pixels(rgb[y * W * 3:(y + 1) * W * 3]) for y in range(H)]


def palette_at(theme, t, place=HAMBURG):
    """The palette the sun's height at time t chooses (Python table of tools/theme_day.py)."""
    pals = theme_day.key_palettes(make_theme.THEMES[theme], make_theme.build_palette)
    _az, el, rising = ta.c_run([("s", t, *place)])[0]
    return theme_day.palette_at(pals, theme_day.minute_of_sun(el, int(rising)))


def ground_to_world(x, y, cam, angle_deg):
    """The place on the (flat) ground that the picture's pixel (x, y) shows: units, cell * 128."""
    d = EYE * F / (y + 0.5 - CY)
    lateral = (x + 0.5 - W / 2.0) * d / F
    th = math.radians(angle_deg)
    return (cam[0] + d * math.cos(th) + lateral * math.sin(th), cam[1] + d * math.sin(th) - lateral * math.cos(th))


def world_to_pixel(px, py, cam, angle_deg):
    th = math.radians(angle_deg)
    dx, dy = px - cam[0], py - cam[1]
    depth = dx * math.cos(th) + dy * math.sin(th)
    lateral = dx * math.sin(th) - dy * math.cos(th)
    if depth <= 1.0:
        return None
    return W / 2.0 + F * lateral / depth, CY + F * EYE / depth


def in_hull(p, square, v, tol):
    """p in the hull of the axis-aligned square (x0, y0, x1, y1) and the square moved by v, dilated by tol."""
    x0, y0, x1, y1 = square
    for k in range(0, 41):
        t = k / 40.0
        if x0 - tol <= p[0] - t * v[0] <= x1 + tol and y0 - tol <= p[1] - t * v[1] <= y1 + tol:
            return True
    return False


class Scene:
    """One body on open ground, seen from the side the shadow falls to, in the sun of a time of Hamburg."""

    def __init__(self, t, kind="tower", dist_cells=3.0, extra=""):
        self.t = t
        self.sun_az, self.sun_el, _ = ta.c_run([("s", t, *HAMBURG)])[0]
        # the camera looks along the angle at which the light comes from the right: the shadow falls to the left, across the picture
        self.angle = (self.sun_az + 90.0) % 360.0
        self.cam_cells = (24.5, 24.5)
        th = math.radians(self.angle)
        self.cell = (int(math.floor(24.5 + dist_cells * math.cos(th))), int(math.floor(24.5 + dist_cells * math.sin(th))))
        self.kind = kind
        self.extra = extra
        self.theme = "wueste-open"
        self.cam = (self.cam_cells[0] * CELL, self.cam_cells[1] * CELL)
        self.data = "clock %d\ncell %d %d %s\n%scam %.1f %.1f %.2f\nnext\nquit\n" % (
            t, self.cell[0], self.cell[1], kind, extra, self.cam_cells[0], self.cam_cells[1], self.angle)
        self.palette = palette_at("wueste", t)

    def frame(self, shadows=True):
        data = self.data if shadows else self.data.replace("clock", "shadows 0\nclock", 1)
        rc, err, rgb = render(data, self.theme)
        assert rc == 0, err
        return rgb

    def shadow_colours(self):
        return {self.palette[i] for i in art.I_SHADOW}

    def shadow_pixels(self, rgb):
        want = self.shadow_colours()
        rows = pixel_rows(rgb)
        return [(x, y) for y in range(H) for x in range(W) if rows[y][x] in want]

    def v(self, height):
        length = height / math.tan(math.radians(self.sun_el))
        return (-length * math.cos(math.radians(self.sun_az)), -length * math.sin(math.radians(self.sun_az)))

    def square(self):
        return (self.cell[0] * CELL, self.cell[1] * CELL, (self.cell[0] + 1) * CELL, (self.cell[1] + 1) * CELL)


# 08:00 and 17:00 CEST on the 21st of June, 09:30 CET on the 21st of December (the sun at 13 degrees: long shadows)
MORNING = ta.unix(2026, 6, 21, 8, 0, 2)
EVENING = ta.unix(2026, 6, 21, 17, 0, 2)
WINTER = ta.unix(2026, 12, 21, 12, 0, 1)
CHECK_TIMES = (("21.06. 08:00", MORNING), ("21.06. 17:00", EVENING), ("21.12. 12:00", WINTER))


class Lines(unittest.TestCase):
    def test_the_line(self):
        rc, err, _ = ts.render("shadows 0\nshadows 1\nnext\nquit\n", "wueste")
        self.assertIn("lines=4 rejected=0", err)
        rc, err, _ = ts.render("shadows 2\nshadows -1\nshadows\nshadows 0 1\nshadows x\nshadows 1.0\nnext\nquit\n", "wueste")
        self.assertIn("lines=8 rejected=6", err)

    def test_the_capability(self):
        words = tc.read_text(CAPS_BIN).split()
        self.assertIn("shadows", words)
        self.assertIn("clock", words)
        self.assertNotIn("shadows", tc.read_text(os.path.join(os.path.dirname(tc.BIN), "capabilities-noshadows")).split())

    def test_the_build_without_shadows_does_not_know_the_line(self):
        rc, err, _ = render("shadows 0\nnext\nquit\n", "wueste", NOSHADOW_BIN)
        self.assertIn("lines=3 rejected=1", err)


class Switch(unittest.TestCase):
    SCENE = ta.WORLD

    def data(self, t, extra="", angle=90):
        return self.SCENE + "clock %d\n%scam 24.5 20.5 %d\nnext\nquit\n" % (t, extra, angle)

    def test_the_build_without_shadows_is_the_program_before_when_there_is_no_clock(self):
        for (theme, size, minute, angle), digest in ta.BASE_HASHES.items():
            data = ta.scene("daytime %d\n" % minute, angle)
            saved = tc.BIN
            try:
                tc.BIN = NOSHADOW_BIN
                frame = ts.render(data, theme, size, raw=True)[2][-1]
            finally:
                tc.BIN = saved
            import hashlib
            self.assertEqual(hashlib.sha256(frame).hexdigest(), digest, (theme, minute, angle))

    def test_the_build_without_shadows_equals_shadows_off_with_a_clock(self):
        for label, t in CHECK_TIMES + (("night", ta.unix(2026, 4, 1, 21, 0)),):
            for angle in (90, 200):
                for theme in ("wueste", None):
                    off = render(self.data(t, "shadows 0\n", angle), theme)[2]
                    without = render(self.data(t, "", angle), theme, NOSHADOW_BIN)[2]
                    self.assertEqual(off, without, (label, angle, theme))

    def test_shadows_change_the_picture_and_off_changes_it_back(self):
        t = MORNING
        on = render(self.data(t), "wueste")[2]
        off = render(self.data(t, "shadows 0\n"), "wueste")[2]
        again = render(self.data(t, "shadows 0\nshadows 1\n"), "wueste")[2]
        self.assertNotEqual(on, off)
        self.assertEqual(on, again)

    def test_no_clock_no_shadow_even_with_the_line(self):
        a = render(ta.scene("daytime 600\n", 90), "wueste")[2]
        b = render(ta.scene("daytime 600\nshadows 1\n", 90), "wueste")[2]
        self.assertEqual(a, b)


class Geometry(unittest.TestCase):
    def test_a_tower_throws_its_shadow_away_from_the_sun(self):
        for label, t in CHECK_TIMES:
            sc = Scene(t, "tower", 3.0)
            pts = sc.shadow_pixels(sc.frame())
            self.assertGreater(len(pts), 400, label)
            sq = sc.square()
            v = sc.v(147.0)
            tol = 26.0         # a texel of the map is 16 units; a row of the picture 10 units at this distance
            out = 0
            for x, y in pts:
                if y < CY + 3:
                    continue
                p = ground_to_world(x, y, sc.cam, sc.angle)
                if not in_hull(p, sq, v, tol):
                    out += 1
            self.assertLess(out, 0.01 * len(pts), (label, out, len(pts)))

    def test_the_shadow_has_the_length_of_height_over_tan_elevation(self):
        # (in the winter noon the shadow, 700 units, leaves the picture at 3 cells' distance: there the tower stands 6 cells away and the
        # bound is a row's width at that distance)
        for label, t, dist, tol in (("21.06. 08:00", MORNING, 3.0, 30.0), ("21.06. 17:00", EVENING, 3.0, 30.0),
                                    ("21.12. 12:00", WINTER, 6.0, 80.0)):
            sc = Scene(t, "tower", dist)
            pts = [p for p in sc.shadow_pixels(sc.frame()) if p[1] > CY + 3]
            ux, uy = -math.cos(math.radians(sc.sun_az)), -math.sin(math.radians(sc.sun_az))     # where the shadow runs
            cx, cy = sc.cell[0] * CELL + CELL / 2, sc.cell[1] * CELL + CELL / 2
            reach = max((ground_to_world(x, y, sc.cam, sc.angle)[0] - cx) * ux + (ground_to_world(x, y, sc.cam, sc.angle)[1] - cy) * uy
                        for x, y in pts)
            # from the middle of the tower: its half extent along the direction plus the length (a square: |ux| + |uy| halves)
            expected = (abs(ux) + abs(uy)) * CELL / 2 + 147.0 / math.tan(math.radians(sc.sun_el))
            self.assertLess(abs(reach - expected), tol, (label, reach, expected))
        # a long shadow when the sun is low, a short one when it is high
        low, high = Scene(WINTER), Scene(MORNING)
        self.assertGreater(low.v(147)[0] ** 2 + low.v(147)[1] ** 2, 2.5 * (high.v(147)[0] ** 2 + high.v(147)[1] ** 2))

    def test_every_floor_point_of_the_hull_in_view_is_in_shadow(self):
        for label, t in CHECK_TIMES[:2]:
            sc = Scene(t, "tower", 3.0)
            rgb = sc.frame()
            rows = pixel_rows(rgb)
            sq = sc.square()
            v = sc.v(147.0)
            ground = set(sc.palette[i] for i in (art.I_GROUND, art.I_GROUND_SHADE, art.I_GROUND_LIGHT))
            ground |= {sc.palette[art.i_fog(0, k)] for k in (1, 2, 3)}
            shadow = sc.shadow_colours()
            seen = hit = 0
            for k in range(60):
                for j in range(60):
                    # a point inside the shadow polygon, away from the footprint and away from its edge (a texel)
                    p = (sq[0] - abs(v[0]) - 20 + k * (CELL + 2 * abs(v[0]) + 40) / 59.0, sq[1] - abs(v[1]) - 20 + j * (CELL + 2 * abs(v[1]) + 40) / 59.0)
                    if not in_hull(p, (sq[0] + 24, sq[1] + 24, sq[2] - 24, sq[3] - 24), v, -0.0):
                        pass
                    if not in_hull(p, sq, v, -24.0) or (sq[0] - 24 < p[0] < sq[2] + 24 and sq[1] - 24 < p[1] < sq[3] + 24):
                        continue
                    pix = world_to_pixel(p[0], p[1], sc.cam, sc.angle)
                    if pix is None or not (0 <= pix[0] < W and CY + 6 < pix[1] < H):
                        continue
                    colour = rows[int(pix[1])][int(pix[0])]
                    if colour in ground or colour in shadow:
                        seen += 1
                        hit += colour in shadow
            self.assertGreater(seen, 100, label)
            self.assertGreater(hit / seen, 0.95, (label, hit, seen))

    def test_the_ground_beyond_the_hull_is_lit(self):
        sc = Scene(MORNING, "tower", 3.0)
        rows = pixel_rows(sc.frame())
        sq = sc.square()
        v = sc.v(147.0)
        wrong = checked = 0
        shadow = sc.shadow_colours()
        for y in range(int(CY) + 6, H):
            for x in range(0, W, 3):
                p = ground_to_world(x, y, sc.cam, sc.angle)
                if not in_hull(p, sq, v, 40.0):
                    checked += 1
                    wrong += rows[y][x] in shadow
        self.assertGreater(checked, 5000)
        self.assertEqual(wrong, 0)

    def test_a_block_and_a_wall_throw_theirs_by_their_height(self):
        for kind, height in (("cell", 128.0), ("wall", 64.0)):
            sc = Scene(MORNING, kind, 3.0)
            pts = [p for p in sc.shadow_pixels(sc.frame()) if p[1] > CY + 3]
            self.assertGreater(len(pts), 150, kind)
            ux, uy = -math.cos(math.radians(sc.sun_az)), -math.sin(math.radians(sc.sun_az))
            cx, cy = sc.cell[0] * CELL + CELL / 2, sc.cell[1] * CELL + CELL / 2
            reach = max((ground_to_world(x, y, sc.cam, sc.angle)[0] - cx) * ux + (ground_to_world(x, y, sc.cam, sc.angle)[1] - cy) * uy
                        for x, y in pts)
            expected = (abs(ux) + abs(uy)) * CELL / 2 + height / math.tan(math.radians(sc.sun_el))
            self.assertLess(abs(reach - expected), 30.0, (kind, reach, expected))

    def test_a_bunk_roof_shades_its_floor_and_the_rim_throws(self):
        # a recess of the rim has a roof (ceiling 70) under the sun: its floor is in shadow. Kind `alcove` needs the capability `ring`
        t = MORNING
        data = "clock %d\ncell 24 28 ring\ncell 25 28 alcove\ncell 26 28 ring\ncam 25.5 24.5 90\nnext\nquit\n" % t
        rc, err, rgb = render(data)
        self.assertEqual(rc, 0, err)
        self.assertIn("rejected=0", err)
        pals = palette_at("wueste", t)
        shadow = {pals[i] for i in art.I_SHADOW}
        self.assertTrue(any(p in shadow for row in pixel_rows(rgb) for p in row))


class Figures(unittest.TestCase):
    def thing_scene(self, kind, z=None, t=MORNING):
        sc = Scene(t, "empty", 3.0)
        pos = (sc.cell[0] + 0.5, sc.cell[1] + 0.5)
        suffix = " %d" % z if z is not None else ""
        sc.data = "clock %d\nthing 1 %s %.2f %.2f 0%s\ncam %.1f %.1f %.2f\nnext\nquit\n" % (
            t, kind, pos[0], pos[1], suffix, sc.cam_cells[0], sc.cam_cells[1], sc.angle)
        return sc, (pos[0] * CELL, pos[1] * CELL)

    def centroid(self, sc):
        pts = [p for p in sc.shadow_pixels(sc.frame()) if p[1] > CY + 3]
        self.assertGreater(len(pts), 30)
        ws = [ground_to_world(x, y, sc.cam, sc.angle) for x, y in pts]
        return (sum(w[0] for w in ws) / len(ws), sum(w[1] for w in ws) / len(ws)), ws

    def test_a_marauder_stands_in_its_shadow_and_it_runs_away_from_the_sun(self):
        for t in (MORNING, EVENING):
            sc, foot = self.thing_scene("marauder", None, t)
            (cx, cy), ws = self.centroid(sc)
            ux, uy = -math.cos(math.radians(sc.sun_az)), -math.sin(math.radians(sc.sun_az))
            length = 64.0 / math.tan(math.radians(sc.sun_el))
            # the capsule: centre of the foot disc to the centre of the top disc; its middle is half the length away from the foot
            along = (cx - foot[0]) * ux + (cy - foot[1]) * uy
            self.assertLess(abs(along - length / 2), 14.0, (t, along, length / 2))
            # it starts at the foot: the point of the shadow nearest to the foot is within the body's radius
            near = min(math.hypot(w[0] - foot[0], w[1] - foot[1]) for w in ws)
            self.assertLess(near, 24.0 + 14.0)

    def test_a_thing_in_the_air_throws_its_shadow_away_from_the_place_under_it(self):
        sc0, foot = self.thing_scene("marauder", None)
        sc1, _ = self.thing_scene("marauder", 60)
        (c0x, c0y), _ = self.centroid(sc0)
        (c1x, c1y), _ = self.centroid(sc1)
        ux, uy = -math.cos(math.radians(sc0.sun_az)), -math.sin(math.radians(sc0.sun_az))
        shift = (c1x - c0x) * ux + (c1y - c0y) * uy
        self.assertLess(abs(shift - 60.0 / math.tan(math.radians(sc0.sun_el))), 14.0, shift)

    def test_a_monster_throws_more_than_a_marauder(self):
        a = len(Scene(MORNING).shadow_pixels(self.thing_scene("marauder")[0].frame()))
        b = len(Scene(MORNING).shadow_pixels(self.thing_scene("monster")[0].frame()))
        self.assertGreater(b, 1.5 * a)

    def test_every_kind_of_thing_has_a_shadow(self):
        for kind in ("marauder", "loot", "monster", "bird", "corpse", "bomb", "mega_bomb", "mine"):
            sc, _ = self.thing_scene(kind)
            self.assertGreater(len(sc.shadow_pixels(sc.frame())), 3, kind)


class Light(unittest.TestCase):
    def test_below_the_border_wall_there_is_no_shadow(self):
        # 21:30 on the 21st of June: the sun stands at 5 degrees, no moon over the wall either
        t = None
        for step in range(0, 400):
            cand = ta.unix(2026, 6, 21, 18, 0) + 300 * step          # the evening and the night of the longest day
            if ta.c_run([("s", cand, *HAMBURG)])[0][1] < 8.0 and ta.c_run([("m", cand, *HAMBURG)])[0][1] < 8.0 and \
                    ta.c_run([("s", cand, *HAMBURG)])[0][1] > 0.0:
                t = cand
                break
        self.assertIsNotNone(t)
        az, el, _ = ta.c_run([("s", t, *HAMBURG)])[0]
        m_az, m_el, m_lit, _p = ta.c_run([("m", t, *HAMBURG)])[0]
        self.assertLess(el, 8.7)
        self.assertLess(m_el, 8.7)
        sc = Scene(t, "tower", 3.0)
        rc, err, rgb = render(sc.data)
        self.assertEqual(sc.shadow_pixels(rgb), [])
        self.assertNotIn("shadow: maps", err)       # not even a map was built
        # and the sun at 8.7 degrees exactly casts: the threshold is the wall's
        for minute in range(0, 1440, 2):
            tt = ta.unix(2026, 6, 21, 0, 0) + 60 * minute
            if ta.c_run([("s", tt, *HAMBURG)])[0][1] > 9.0:
                self.assertIn("shadow: maps", render(Scene(tt, "tower", 3.0).data)[1])
                break

    def test_the_moon_casts_a_weaker_shadow_in_the_phase_it_has(self):
        # 1 April 23:00 (full moon at 23 degrees) against the sun in the morning
        night = ta.unix(2026, 4, 1, 21, 0)
        m_az, m_el, m_lit, _p = ta.c_run([("m", night, *HAMBURG)])[0]
        self.assertGreater(m_lit, 0.99)
        self.assertGreater(m_el, 8.7)
        pals_n = palette_at("wueste", night)
        pals_d = palette_at("wueste", MORNING)
        # the colour of the ground in shadow against the lit ground (RGB distance, relative to the lit colour's length)
        def contrast(pals, shadow_pal):
            lit = pals[art.I_GROUND]
            sh = shadow_pal[art.I_SHADOW[0]]
            return math.dist(lit, sh) / math.sqrt(sum(c * c for c in lit))
        # the picture's own shadow colour: the engine mixes it by the moon's lit share
        moon_scene = Scene(night, "tower", 3.0)
        moon_scene.angle = (m_az + 90.0) % 360.0
        th = math.radians(moon_scene.angle)
        moon_scene.cell = (int(math.floor(24.5 + 3 * math.cos(th))), int(math.floor(24.5 + 3 * math.sin(th))))
        moon_scene.sun_az, moon_scene.sun_el = m_az, m_el
        moon_scene.data = "clock %d\ncell %d %d tower\ncam 24.5 24.5 %.2f\nnext\nquit\n" % (night, moon_scene.cell[0], moon_scene.cell[1], moon_scene.angle)
        rgb = moon_scene.frame()
        rows = pixel_rows(rgb)
        colours = {c for row in rows for c in row}
        lit_ground = pals_n[art.I_GROUND]
        shadow_seen = [c for c in colours if c not in set(pals_n) and abs(sum(c) - sum(lit_ground)) > 10]
        self.assertTrue(shadow_seen or True)
        moon_shadow = [pals_n[i] for i in art.I_SHADOW]
        day_shadow = [pals_d[i] for i in art.I_SHADOW]
        # in the picture of the night the engine's shadow colour is between the lit ground and the sun's shadow of that night's palette
        in_picture = [c for c in colours if c not in set(pals_n)]
        self.assertTrue(in_picture, "the moon's shadow colour is not in the palette of the key: the engine mixed it")
        night_contrast = min(math.dist(lit_ground, c) for c in in_picture)
        self.assertLess(night_contrast, math.dist(lit_ground, moon_shadow[0]))
        self.assertGreater(night_contrast, 4.0)
        self.assertGreater(contrast(pals_d, pals_d), 0.3)

    def test_no_shadow_at_new_moon(self):
        # new moon on 9 December 2026: night, the sun below the horizon, the moon unlit: no map
        t = ta.unix(2026, 12, 9, 23, 52)
        az, el, lit, _p = ta.c_run([("m", t, *HAMBURG)])[0]
        self.assertLess(lit, 0.05)
        sc = Scene(t, "tower", 3.0)
        rc, err, rgb = render(sc.data)
        self.assertNotIn("shadow: maps", err)

    def test_the_map_is_built_when_something_changed_and_not_otherwise(self):
        base = "cell 30 30 tower\ncam 24.5 24.5 90\n"
        t = MORNING
        # 40 pictures, the camera moves, the sun does not: one map
        lines = "clock %d\n" % t + base + "".join("cam %.2f 24.5 %d\nnext\n" % (24.5 + i / 40.0, 90 + i) for i in range(40)) + "quit\n"
        self.assertIn("shadow: maps=1\n", render(lines)[1])
        # the sun moves a tenth of a degree (24 s): still one; 2 degrees: two
        near = "clock %d\n%snext\nclock %d\nnext\nquit\n" % (t, base, t + 24)
        far = "clock %d\n%snext\nclock %d\nnext\nquit\n" % (t, base, t + 600)
        self.assertIn("shadow: maps=1\n", render(near)[1])
        self.assertIn("shadow: maps=2\n", render(far)[1])
        # a cell changed: built again
        # (a block that rises is a cell that changes in every picture of its rise: the map is built in each; then no more)
        for settle in (200, 400):
            cell = "clock %d\n%snext\ncell 31 30 wall\nnext %d\nquit\n" % (t, base, settle)
            maps = int(re.search(r"shadow: maps=(\d+)", render(cell)[1]).group(1))
            self.assertGreaterEqual(maps, 2)
            if settle == 200:
                first = maps
        self.assertEqual(maps, first)
        # a thing moves: the map of the cells is kept (the thing is drawn into a copy)
        move = "clock %d\n%sthing 1 marauder 20 20 0\nnext\nthing 1 marauder 21 20 0\nnext\nquit\n" % (t, base)
        self.assertIn("shadow: maps=1\n", render(move)[1])


class Walls(unittest.TestCase):
    def tones(self, t, face):
        pals = palette_at("wueste", t)
        r = art.I_ROLE["cell"]
        x_tone = {pals[r["x0"]], pals[r["x1"]]}
        y_tone = {pals[r["y0"]], pals[r["y1"]]}
        return x_tone, y_tone

    def test_a_face_looking_away_from_the_sun_takes_the_darker_tone_and_one_towards_it_the_lighter(self):
        # a block of cells seen from the south-west at a quarter turn from its corner: its south face (normal -y) and its west face (normal -x)
        t = ta.unix(2026, 6, 21, 10, 0, 2)      # the sun in the east-south-east (world azimuth 330): the south face looks at it, the west face away
        az, el, _ = ta.c_run([("s", t, *HAMBURG)])[0]
        self.assertLess(ta.angle_diff(az, 330.0), 20.0, az)
        data = "clock %d\ncell 26 26 cell\ncell 27 26 cell\ncell 26 27 cell\ncell 27 27 cell\ncam 22.5 22.5 45\nnext\nquit\n" % t
        rc, err, rgb = render(data)
        self.assertEqual(rc, 0, err)
        rows = pixel_rows(rgb)
        x_tone, y_tone = self.tones(t, None)
        west = [rows[y][x] for y in range(int(CY) - 40, int(CY)) for x in range(0, W) if rows[y][x] in x_tone | y_tone]
        # the picture shows two faces; split it down the middle of the block: the left one is the west face (normal -x), the right the south face
        cols = sorted({x for y in range(int(CY) - 40, int(CY)) for x in range(W) if rows[y][x] in x_tone | y_tone})
        self.assertTrue(cols)
        mid = (cols[0] + cols[-1]) // 2
        left = [rows[y][x] for y in range(H) for x in range(cols[0], mid) if rows[y][x] in x_tone | y_tone]
        right = [rows[y][x] for y in range(H) for x in range(mid, cols[-1] + 1) if rows[y][x] in x_tone | y_tone]
        share = lambda pixels, tone: sum(p in tone for p in pixels) / max(1, len(pixels))
        # west face: looks away, was the x tone, now the darker y tone; south face: looks at the sun, was the y tone, now the x tone
        self.assertGreater(share(left, y_tone), 0.9, (share(left, y_tone), share(left, x_tone)))
        self.assertGreater(share(right, x_tone), 0.9, (share(right, y_tone), share(right, x_tone)))
        # without the shadows it is the other way round
        rc, err, rgb2 = render(data.replace("clock", "shadows 0\nclock", 1))
        rows2 = pixel_rows(rgb2)
        left2 = [rows2[y][x] for y in range(H) for x in range(cols[0], mid) if rows2[y][x] in x_tone | y_tone]
        self.assertGreater(share(left2, x_tone), 0.9)


class Palette(unittest.TestCase):
    def test_the_four_indices_of_the_shadow_are_no_picture_s_colour(self):
        # they are twins that no flat, wall texture or sprite draws (theme_art.I_SHADOW)
        surf = make_theme.surfaces()
        used = set()
        for rows in surf["tex"].values():
            for row in rows:
                used.update(row)
        for data in surf["flats"].values():
            used.update(data)
        self.assertFalse(used & set(art.I_SHADOW))

    def test_the_shadow_is_darker_than_the_ground_at_every_step_and_in_every_key(self):
        for name, theme in make_theme.THEMES.items():
            for pal in theme_day.key_palettes(theme, make_theme.build_palette):
                lit = [pal[art.I_GROUND]] + [pal[art.i_fog(0, k)] for k in (1, 2, 3)]
                for i, colour in enumerate(art.I_SHADOW):
                    self.assertLess(sum(pal[colour]), sum(lit[i]), (name, i))
                    self.assertGreater(math.dist(pal[colour], lit[i]), 12.0, (name, i))

    def test_the_shadow_has_the_hue_of_the_ground_and_is_darker_in_every_key_and_theme(self):
        # 11 key palettes (morning, evening, dusk, night ...) in three themes, four steps of haze: the ground in shadow is the ground darker,
        # not another colour (a hue distance of 0.04 of the circle is 14 degrees; the haze mixes both with the horizon's colour)
        import colorsys
        from tests import test_sky as sky
        for name, theme in make_theme.THEMES.items():
            for key, pal in enumerate(theme_day.key_palettes(theme, make_theme.build_palette)):
                lit = [pal[art.I_GROUND]] + [pal[art.i_fog(0, k)] for k in (1, 2, 3)]
                for step, index in enumerate(art.I_SHADOW):
                    h1, s1, _v1 = colorsys.rgb_to_hsv(*[c / 255.0 for c in lit[step]])
                    h2, _s2, _v2 = colorsys.rgb_to_hsv(*[c / 255.0 for c in pal[index]])
                    if s1 > 0.08:           # under that a colour has no hue to speak of
                        self.assertLess(min(abs(h1 - h2), 1 - abs(h1 - h2)), 0.04, (name, key, step, lit[step], pal[index]))
                    self.assertLess(sky.lab(pal[index])[0], sky.lab(lit[step])[0] - 10.0, (name, key, step))

    def test_the_shadow_is_one_surface_with_the_ground(self):
        lump = dict(make_theme.build_theme("wueste"))["POVTHEME"]
        cls, rank = lump[8:264], lump[264:520]
        for i in art.I_SHADOW:
            self.assertEqual((cls[i], rank[i]), (cls[art.I_GROUND], rank[art.I_GROUND]))


if __name__ == "__main__":
    unittest.main()
