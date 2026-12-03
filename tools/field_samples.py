#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Draw the bunk's field in every theme: out/muster-kraftfeld/kraftfeld-<theme>-<view>-<size>.png. Standard library only.

    make -C doomgeneric -f Makefile.headless
    python3 tools/make_map.py                      # assets/cosmergon.wad (once)
    python3 tools/field_samples.py [--out out/muster-kraftfeld] [--size 672x324] [--dim 32]

The scene is the one of tools/ring_samples.py (what a bridge sends for a field of `dim` cells), with marauders standing in some
bunks of the south wall: the bunks at the window columns 13 and 17 are occupied, the one at 15 between them (and the ones at 11)
are empty, for the comparison. Views (all by day unless the name says night):

  frontal       a bunk face on from 6 m, the marauder in it
  frontal-weit  the same from 13 m: the occupied bunk between empty ones
  schraeg       slanting at the wall from the field: the occupied bunk and the empty ones next to it
  von-innen     from inside the occupied bunk through its field into the open field, a second marauder beside the camera
  phase-1, -2   the frontal view twice, ten steps (two pictures of the field) apart
  frontal-nacht, schraeg-nacht   the first two views at midnight
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import make_theme  # noqa: E402
import ppm2png  # noqa: E402
import ring_samples  # noqa: E402

THEME_ORDER = ring_samples.THEME_ORDER
OCCUPIED = (13, 17)                         # window columns of the bunks (south wall, field of 32) in which a marauder stands
# (name, daytime, camera x, camera y (relative to the face of the wall), angle, steps to the picture)
VIEWS = (
    ("frontal", 720, 13.5, 1.6, 270.0, 1),
    ("frontal-weit", 720, 13.5, 3.2, 270.0, 1),
    ("schraeg", 720, 11.2, 1.5, 320.0, 1),
    ("von-innen", 720, 13.15, -0.9, 90.0, 1),
    ("phase-1", 720, 13.5, 1.6, 270.0, 1),
    ("phase-2", 720, 13.5, 1.6, 270.0, 10),
    ("frontal-nacht", 0, 13.5, 1.6, 270.0, 1),
    ("schraeg-nacht", 0, 11.2, 1.5, 320.0, 1),
)


def face_y(dim: int) -> float:
    """The window y of the field side of the south wall (the ring row is one less)."""
    return ring_samples.window(dim)[1] + ring_samples.GRID - 1 - dim + 1.0


def scene(dim: int) -> tuple[list[str], list[str], list[int]]:
    """(lines of the field, lines of the views, the number of the last frame of each view)."""
    face = face_y(dim)
    lines = ring_samples.control_lines(dim)
    for i, col in enumerate(OCCUPIED):
        lines.append("thing %d marauder %.2f %.2f 90" % (i + 1, col + 0.5, face - 0.5))
    out, frames, total = [], [], 0
    for name, daytime, x, dy, angle, steps in VIEWS:
        if name == "von-innen":         # a second marauder beside the camera, only for this view
            out.append("thing 9 marauder 13.75 %.2f 90" % (face - 0.4))
        out += ["daytime %d" % daytime, "cam %.2f %.2f %.1f" % (x, face + dy, angle), "next %d" % steps]
        if name == "von-innen":
            out.append("gone 9")
        total += steps
        frames.append(total - 1)
    return lines, out, frames


def run_engine(theme_wad: str, work: str, size: str, dim: int) -> tuple[list[str], list[int]]:
    binary = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless")
    cmd = [binary, "-iwad", os.path.join(ROOT, "assets", "freedoom", "freedoom1.wad"),
           "-file", os.path.join(ROOT, "assets", "cosmergon.wad"), "-pov-theme", theme_wad, "-pov-control",
           "-warp", "1", "1", "-pov-size", size, "-pov-rise", "0"]
    os.makedirs(work, exist_ok=True)
    field, views, frames = scene(dim)
    proc = subprocess.run(cmd, input="\n".join(field + views + ["quit"]) + "\n", text=True,
                          env=dict(os.environ, POV_OUT=work), capture_output=True, check=False)
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise SystemExit("engine failed (%d)" % proc.returncode)
    return [os.path.join(work, f) for f in sorted(os.listdir(work)) if f.endswith(".ppm")], frames


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "out", "muster-kraftfeld"))
    ap.add_argument("--size", default="672x324")
    ap.add_argument("--dim", type=int, default=32)
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    work = os.path.join(out, "_ppm")
    shutil.rmtree(work, ignore_errors=True)
    os.makedirs(out, exist_ok=True)
    try:
        for letter, name in THEME_ORDER:
            wad = os.path.join(out, "_theme-%s.wad" % name)
            with open(wad, "wb") as handle:
                handle.write(make_theme.wad_bytes(make_theme.build_theme(name)))
            ppms, frames = run_engine(wad, os.path.join(work, name), args.size, args.dim)
            os.remove(wad)
            for view, frame in zip(VIEWS, frames):
                w, h, pix = ppm2png.read_ppm(ppms[frame])
                ppm2png.write_png(os.path.join(out, "kraftfeld-%s-%s-%s.png" % (letter, view[0], args.size)), w, h, pix)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("wrote", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
