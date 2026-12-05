#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Samples of the sun, the moon and the cast shadows (cos20 #1039, COSMERGON.md, "Shadows").

    make -C doomgeneric -f Makefile.headless
    python3 tools/shadow_samples.py [--out DIR] [--theme wueste]

Writes into DIR (default out/muster-schatten):
  hamburg-<date>-<hhmm>.png     a place in the open with a wall, a tower, a block of cells and a monster (with a marauder and a bird),
                                Hamburg at the local time, the view a quarter turn from the sun's azimuth towards it, so that the shadows
                                come across the picture and the sun is in it when it stands under 26 degrees (dates 21.06. and 21.12.,
                                08:00, 12:00 and 17:00 local time)
  hamburg-vollmond-2304.png     the same at 23:00 CEST on 1 April 2026 (full moon at 23 degrees), looking at the moon
  aufsicht-<date>-<hhmm>.png    the measurement of direction and length: the shadow pixels of a single tower, taken back to places on the
                                ground, over the footprint and the hull of footprint and footprint + height / tan(elevation) (green), the
                                direction away from the sun (arrow); the camera is the dot
  <name>.txt                    its numbers (azimuth, elevation, the measured and the computed reach)
Standard library only.
"""

from __future__ import annotations

import argparse
import calendar
import math
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import make_theme  # noqa: E402
import ppm2png  # noqa: E402

CELL = 128.0
W, H = 672, 324


def unix(y, m, d, hh, mm, offset):
    return calendar.timegm((y, m, d, hh, mm, 0)) - offset * 3600


def run(binary, theme_path, data, size="672x324"):
    cmd = [binary, "-iwad", os.path.join(ROOT, "assets", "freedoom", "freedoom1.wad"), "-file", os.path.join(ROOT, "assets", "cosmergon.wad"),
           "-pov-theme", theme_path, "-pov-control", "-warp", "1", "1", "-pov-size", size]
    with tempfile.TemporaryDirectory() as out:
        env = dict(os.environ, POV_OUT=out, POV_EVERY="1")
        subprocess.run(cmd, input=data.encode(), env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True)
        names = sorted(n for n in os.listdir(out) if n.endswith(".ppm"))
        with open(os.path.join(out, names[-1]), "rb") as handle:
            return handle.read()


def cluster(cx, cy):
    """A wall, a tower, a block of cells and creatures round the cell (cx, cy)."""
    cells = ["cell %d %d wall" % (cx + dx, cy) for dx in range(-2, 2)]
    cells += ["cell %d %d tower" % (cx + 3, cy + 1)]
    cells += ["cell %d %d cell" % (cx - 5 + dx, cy + 1 + dy) for dx in range(2) for dy in range(2)]
    things = ["thing 1 monster %.1f %.1f 270" % (cx + 0.5, cy - 2.5), "thing 2 marauder %.1f %.1f 0" % (cx - 1.5, cy - 1.5),
              "thing 3 bird %.1f %.1f 0" % (cx + 2.5, cy - 1.5), "thing 4 marauder %.1f %.1f 90" % (cx + 4.5, cy - 2.5)]
    return "\n".join(cells + things) + "\n"


class Canvas:
    """A raster to draw the top view on: x east to the right, y north up."""

    def __init__(self, w, h, centre, scale):
        self.w, self.h, self.c, self.k = w, h, centre, scale
        self.px = bytearray(b"\xf4\xf1\xe8" * (w * h))

    def to_px(self, p):
        return int(round(self.w / 2 + (p[0] - self.c[0]) * self.k)), int(round(self.h / 2 - (p[1] - self.c[1]) * self.k))

    def dot(self, x, y, colour, r=0):
        for j in range(y - r, y + r + 1):
            for i in range(x - r, x + r + 1):
                if 0 <= i < self.w and 0 <= j < self.h:
                    self.px[3 * (j * self.w + i):3 * (j * self.w + i) + 3] = bytes(colour)

    def line(self, a, b, colour, r=0):
        (x0, y0), (x1, y1) = self.to_px(a), self.to_px(b)
        n = max(abs(x1 - x0), abs(y1 - y0), 1)
        for i in range(n + 1):
            self.dot(x0 + (x1 - x0) * i // n, y0 + (y1 - y0) * i // n, colour, r)

    def polygon(self, pts, colour, r=0):
        for i in range(len(pts)):
            self.line(pts[i], pts[(i + 1) % len(pts)], colour, r)


def hull(points):
    pts = sorted(set(points))

    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and (out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0]) <= 0:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(pts[::-1])


def top_view(outdir, name, scene, rgb):
    """The measurement: where the picture's shadow pixels lie on the ground against the hull of footprint and moved footprint."""
    from tests import test_shadow as tsh
    pts = [p for p in scene.shadow_pixels(rgb) if p[1] > tsh.CY + 3]
    ground = [tsh.ground_to_world(x, y, scene.cam, scene.angle) for x, y in pts]
    sq = scene.square()
    v = scene.v(147.0)
    corners = [(sq[0], sq[1]), (sq[2], sq[1]), (sq[2], sq[3]), (sq[0], sq[3])]
    poly = hull(corners + [(c[0] + v[0], c[1] + v[1]) for c in corners])
    centre = ((sq[0] + sq[2]) / 2 + v[0] / 2, (sq[1] + sq[3]) / 2 + v[1] / 2)
    cv = Canvas(720, 540, centre, 0.42)
    for i in range(-30, 80):               # the cells' grid
        a, b = i * CELL, (i + 1) * CELL
        cv.line((a, -4000), (a, 12000), (226, 222, 210))
        cv.line((-4000, a), (12000, a), (226, 222, 210))
    cv.polygon(corners, (90, 90, 90), 1)
    cv.polygon(poly, (30, 160, 70), 1)
    for g in ground:
        x, y = cv.to_px(g)
        cv.dot(x, y, (40, 90, 200), 1)
    ux, uy = -math.cos(math.radians(scene.sun_az)), -math.sin(math.radians(scene.sun_az))
    mid = ((sq[0] + sq[2]) / 2, (sq[1] + sq[3]) / 2)
    cv.line(mid, (mid[0] + ux * 300, mid[1] + uy * 300), (200, 40, 40), 1)
    x, y = cv.to_px(scene.cam)
    cv.dot(x, y, (0, 0, 0), 4)
    path = os.path.join(outdir, name + ".png")
    ppm2png.write_png(path, cv.w, cv.h, bytes(cv.px))
    reach = max((g[0] - mid[0]) * ux + (g[1] - mid[1]) * uy for g in ground)
    expected = (abs(ux) + abs(uy)) * CELL / 2 + 147.0 / math.tan(math.radians(scene.sun_el))
    return ("%s: sun azimuth %.1f elevation %.1f; shadow runs towards %.1f degrees; reach from the tower's middle: measured %.0f units, computed %.0f "
            "(height 147 / tan(elevation) + the half extent of the square along the direction)" % (
                name, scene.sun_az, scene.sun_el, math.degrees(math.atan2(uy, ux)) % 360, reach, expected))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "muster-schatten"))
    ap.add_argument("--theme", default="wueste")
    args = ap.parse_args()
    from tests import test_astro as ta
    ta.build_harness()
    os.makedirs(args.out, exist_ok=True)
    binary = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless")
    with tempfile.TemporaryDirectory() as work:
        theme = os.path.join(work, "theme.wad")
        with open(theme, "wb") as handle:
            handle.write(make_theme.wad_bytes(make_theme.build_theme(args.theme)))
        place = ta.HAMBURG
        shots = []
        for date, offset, label in (((2026, 6, 21), 2, "2026-06-21"), ((2026, 12, 21), 1, "2026-12-21")):
            for hour, minute in ((8, 0), (11, 0), (12, 0), (13, 30), (17, 0)) if offset == 1 else ((8, 0), (12, 0), (17, 0)):
                shots.append((unix(*date, hour, minute, offset), "hamburg-%s-%02d%02d" % (label, hour, minute), "sun"))
        shots.append((unix(2026, 4, 1, 23, 0, 2), "hamburg-vollmond-2026-04-01-2300", "moon"))
        notes = []
        for t, name, body in shots:
            sun = ta.c_run([("s", t, *place)])[0]
            moon = ta.c_run([("m", t, *place)])[0]
            az, el = (sun[0], sun[1]) if body == "sun" else (moon[0], moon[1])
            angle = (az + (22.0 if body == "sun" else 0.0)) % 360.0
            if body == "sun" and el > 26.0:
                angle = (az + 35.0) % 360.0
            th = math.radians(angle)
            cx, cy = int(round(24.5 + 8 * math.cos(th))), int(round(24.5 + 8 * math.sin(th)))
            cx, cy = max(7, min(40, cx)), max(7, min(40, cy))
            data = "clock %d\n" % t + cluster(cx, cy) + "cam 24.5 24.5 %.2f\nnext\nquit\n" % angle
            ppm = run(binary, theme, data)
            path = os.path.join(args.out, name + ".ppm")
            with open(path, "wb") as handle:
                handle.write(ppm)
            w, h, px = ppm2png.read_ppm(path)
            ppm2png.write_png(os.path.join(args.out, name + ".png"), w, h, px)
            os.remove(path)
            notes.append("%s: %s azimuth %.1f elevation %.1f (world axes), view %.1f, moon lit %.3f" % (name, body, az, el, angle, moon[2]))
        from tests import test_shadow as tsh
        tsh.ta.ensure_sky_work()
        for t, name, dist in ((unix(2026, 6, 21, 8, 0, 2), "aufsicht-2026-06-21-0800", 3.0), (unix(2026, 6, 21, 17, 0, 2), "aufsicht-2026-06-21-1700", 3.0),
                              (unix(2026, 12, 21, 12, 0, 1), "aufsicht-2026-12-21-1200", 6.0)):
            sc = tsh.Scene(t, "tower", dist)
            ppm = run(binary, theme, sc.data)
            path = os.path.join(work, "x.ppm")
            with open(path, "wb") as handle:
                handle.write(ppm)
            rgb = ppm2png.read_ppm(path)[2]
            notes.append(top_view(args.out, name, sc, rgb))
        with open(os.path.join(args.out, "muster.txt"), "w") as handle:
            handle.write("\n".join(notes) + "\n")
        print("\n".join(notes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
