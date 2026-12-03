#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Time per picture of the headless engine with the bunk's field: the south wall with its 16 bunks in view, with a marauder in
every bunk (16 fields) against the same scene without a marauder (none).

    make -C doomgeneric -f Makefile.headless
    python3 tools/measure_field.py [--frames 400] [--repeat 3] [--bin PATH] [--theme-tools DIR]

The camera stands in the middle of the field, 16 cells off the wall, and turns a little, so that all bunks are in the picture all the
time (a picture is drawn each step: the fields crackle on). The engine writes no frame but the last (POV_EVERY) and its own
measure (`work_ms` on stderr) leaves the writing out. `--bin` runs the same scene on an older build (it ignores the field).
Standard library only.
"""

from __future__ import annotations

import argparse
import importlib
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import field_samples  # noqa: E402
import ring_samples  # noqa: E402

SIZES = ("672x324", "1280x800")
DIM = 32


def lines(occupied: bool, frames: int) -> str:
    out = ring_samples.control_lines(DIM)
    face = field_samples.face_y(DIM)
    ox = ring_samples.window(DIM)[0]
    bunks = [i * 2 + 1 - ox for i in range(16) if i * 2 + 1 not in ring_samples.SHAFT_POS]      # field position -> window column
    if occupied:
        out += ["thing %d marauder %.2f %.2f 90" % (i, col + 0.5, face - 0.5) for i, col in enumerate(bunks)]
    for i in range(frames):
        t = i / frames
        out.append("cam %.3f %.3f %.2f" % (16.0 - ox, face + 15.0, 270.0 + 6.0 * math.sin(4 * math.pi * t)))
        out.append("next")
    out.append("quit")
    return "\n".join(out) + "\n"


def run(binary: str, theme: str, size: str, data: str) -> tuple[float, float, str]:
    cmd = [binary, "-iwad", os.path.join(ROOT, "assets", "freedoom", "freedoom1.wad"),
           "-file", os.path.join(ROOT, "assets", "cosmergon.wad"), "-pov-theme", theme, "-pov-control", "-warp", "1", "1",
           "-pov-size", size]
    out = tempfile.mkdtemp(prefix="pov-measure-")
    try:
        env = dict(os.environ, POV_OUT=out, POV_EVERY="1000000")
        proc = subprocess.run(cmd, input=data, text=True, env=env, capture_output=True, check=True, cwd=os.path.dirname(binary))
    finally:
        shutil.rmtree(out, ignore_errors=True)
    m = re.search(r"work_ms=([\d.]+) worst_ms=([\d.]+)", proc.stderr)
    return float(m.group(1)), float(m.group(2)), proc.stderr


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--frames", type=int, default=400)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--bin", default=os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless"))
    ap.add_argument("--theme-tools", default=HERE, help="the tools directory whose make_theme.py makes the theme")
    args = ap.parse_args()
    sys.path.insert(0, args.theme_tools)
    make_theme = importlib.import_module("make_theme")
    work = tempfile.mkdtemp(prefix="pov-theme-")
    try:
        theme = os.path.join(work, "theme.wad")
        with open(theme, "wb") as handle:
            handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
        print("%d pictures per run, %d runs; ms per picture without writing it; theme wueste" % (args.frames, args.repeat))
        print("%-10s %-14s %8s %10s" % ("size", "scene", "mean", "slowest"))
        for size in SIZES:
            for label, occupied in (("no field", False), ("16 fields", True)):
                data = lines(occupied, args.frames)
                runs = [run(args.bin, theme, size, data) for _ in range(args.repeat)]
                if "rejected=0" not in runs[0][2]:
                    print("warning: lines were rejected (an older program?)", file=sys.stderr)
                print("%-10s %-14s %8.2f %10.2f   runs: %s" % (size, label, sum(r[0] for r in runs) / len(runs),
                                                              max(r[1] for r in runs), " ".join("%.2f" % r[0] for r in runs)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
