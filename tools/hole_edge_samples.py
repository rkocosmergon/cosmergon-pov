#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Pictures of the hole's edge (`-pov-hole-edge <depth>`, doomgeneric/pov_control.c): the hole's floor lies `depth` units under the
ground, the edge towards open ground is a broken face with texture, and on the edge towards an empty cell stands a low broken rim.
Two versions of each scene: off (`-pov-hole-edge 0`, the build as it was) and the default (16); theme `wueste`, sizes 672x324
and 1280x800. Standard library only.

    make -C doomgeneric -f Makefile.headless
    python3 tools/hole_edge_samples.py [--out DIR] [--theme wueste] [--old-bin BIN]

Scenes: A a hole of 2 x 2 cells 2.5 cells ahead (below it: bare floor, walls, a marauder), B the same hole from 10 cells,
C one hole seen from the side from 4 cells, with a wall and a heap of rubble beside it, D the rim close up (the camera looks
over the rim into the hole). With --old-bin the pictures of the "off" version are compared byte for byte with those of the
given (unchanged) build and the result is printed.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import make_theme  # noqa: E402
import ppm2png  # noqa: E402

SIZES = ("672x324", "1280x800")
VERSIONS = (("aus", 0), ("standard", None))


def cells(kind, box, prefix=""):
    x0, x1, y0, y1 = box
    return ["%scell %d %d %s" % (prefix, x, y, kind) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def scene_a(eye_x):
    lines = cells("hole", (27, 28, 24, 25))
    lines += ["below 1 cell 0 0 empty"] + cells("wall", (28, 28, 24, 25), "below 1 ")
    lines += ["below 1 cell 30 22 cell", "below 1 cell 30 23 cell", "below 1 cell 26 27 tower",
              "below 1 thing 1 marauder 27.5 24.6 180"]
    return lines + ["cam %.1f 25.0 0" % eye_x, "next"]


def scene_c():
    lines = ["cell 28 26 hole", "cell 30 25 wall", "cell 30 26 wall", "cell 30 27 wall",
             "cell 26 28 rubble", "cell 27 28 rubble", "cell 26 29 rubble", "cell 27 29 rubble"]
    lines += ["below 1 cell 0 0 empty", "below 1 cell 28 27 wall", "below 1 thing 1 marauder 28.5 26.4 90"]
    return lines + ["cam 25.0 24.0 35", "next"]


SCENES = (("A-nah", scene_a(24.5)), ("B-fern", scene_a(17.5)), ("C-einzeln-schraeg", scene_c()),
          ("D-dicht", scene_a(25.6)))


def engine(theme_wad, size, lines, work, edge, binary):
    cmd = [binary, "-iwad", os.path.join(ROOT, "assets", "freedoom", "freedoom1.wad"),
           "-file", os.path.join(ROOT, "assets", "cosmergon.wad")]
    if theme_wad:
        cmd += ["-pov-theme", theme_wad]
    cmd += ["-pov-control", "-warp", "1", "1", "-pov-size", size, "-pov-rise", "0"]
    if edge is not None:
        cmd += ["-pov-hole-edge", str(edge)]
    os.makedirs(work, exist_ok=True)
    for f in os.listdir(work):
        if f.endswith(".ppm"):
            os.remove(os.path.join(work, f))
    proc = subprocess.run(cmd, input="\n".join(lines) + "\nquit\n", text=True, env=dict(os.environ, POV_OUT=work),
                          capture_output=True, check=False)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise SystemExit("engine failed")
    frames = [os.path.join(work, f) for f in sorted(os.listdir(work)) if f.endswith(".ppm")]
    return frames[-1], proc.stderr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "loch-edge"))
    ap.add_argument("--theme", default="wueste")
    ap.add_argument("--bin", default=os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless"))
    ap.add_argument("--old-bin", help="the build before the edge (0f58f0d): the pictures of 'aus' must equal its pictures byte for byte")
    args = ap.parse_args()
    out = args.out
    work = os.path.join(out, "_work")
    os.makedirs(out, exist_ok=True)
    same, differ = 0, []
    for name, edge in VERSIONS:
        wad = os.path.join(out, "_theme-%s.wad" % name)
        with open(wad, "wb") as handle:
            handle.write(make_theme.wad_bytes(make_theme.build_theme(args.theme)))
        for scene, lines in SCENES:
            for size in SIZES:
                ppm, err = engine(wad, size, lines, work, edge, args.bin)
                for line in err.splitlines():
                    if line.startswith("pov-control:") or "rejected=0" not in line and line.startswith("control:"):
                        print("%s %s %s: %s" % (scene, name, size, line))
                w, h = size.split("x")
                convert(ppm, os.path.join(out, "%s-%s-%s.png" % (scene, name, w)))
                if edge == 0 and args.old_bin:
                    old, _ = engine(wad, size, lines, work + "-old", None, args.old_bin)
                    a = hashlib.sha256(open(ppm, "rb").read()).hexdigest()
                    b = hashlib.sha256(open(old, "rb").read()).hexdigest()
                    if a == b:
                        same += 1
                    else:
                        differ.append("%s %s" % (scene, size))
        os.remove(wad)
    if args.old_bin:
        print("byte for byte equal to the old build with `-pov-hole-edge 0`: %d pictures equal, %d differ %s" % (same, len(differ), differ))
        return 1 if differ else 0
    return 0


def convert(ppm, png):
    w, h, pix = ppm2png.read_ppm(ppm)
    ppm2png.write_png(png, w, h, pix)


if __name__ == "__main__":
    sys.exit(main())
