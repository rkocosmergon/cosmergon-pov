#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Time per picture with a fight in view, theme `wueste` (COSMERGON.md, "Walking and fighting").

    make -C doomgeneric -f Makefile.headless
    python3 tools/measure_fight.py [--frames 400] [--repeat 3] [--sizes 672x324 1280x800] [--old-bin out/old/pov-before-fight
                                   --old-theme out/old/theme-before-fight-wueste.wad]

Four scenes of 20 marauders around a camera that swings a little in every picture: `standing` (the lines are sent once), `walking`
(every marauder moves in every picture, so it shows its walking cycle), `fighting` (walking, and every picture three of them fire
at an angle of their own: up to eight traces and flashes in view, the most the program shows) and `shots` (standing, and the same
shots). The engine's own measure (`work_ms`: control lines, renderer, outline pass, conversion to RGB, not the writing of the
picture) is the figure, mean of the runs. With --old-bin the scenes `standing` and `walking` run on that build with its theme
(it has no fight, so no `shot` lines). Standard library only.
"""

from __future__ import annotations

import argparse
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
import make_theme  # noqa: E402

SHOOTERS = 20


def position(i: int, k: int, move: bool) -> str:
    x = 26.0 + (i // 5) * 1.1 + (0.01 * (k % 40) if move else 0.0)
    y = 22.5 + (i % 5) * 1.0 + (i // 5) * 0.2
    return "thing %d marauder %.3f %.3f %d" % (i, x, y, (45 * i) % 360)


def lines(scene: str, frames: int, fight_lines: bool) -> str:
    move = scene in ("walking", "fighting")
    out = [position(i, 0, move) for i in range(SHOOTERS)]
    for k in range(frames):
        if move and k:
            out += [position(i, k, True) for i in range(SHOOTERS)]
        if fight_lines and scene in ("fighting", "shots"):
            out += ["shot %d %d" % ((3 * k + j) % SHOOTERS, (37 * (3 * k + j)) % 360) for j in range(3)]
        out.append("cam 24.5 24.5 %.2f" % (12 * math.sin(k / 9.0)))
        out.append("next")
    out.append("quit")
    return "\n".join(out) + "\n"


def run(binary: str, theme: str, data: str, size: str) -> float:
    cmd = [binary, "-iwad", os.path.join(ROOT, "assets", "freedoom", "freedoom1.wad"), "-file",
           os.path.join(ROOT, "assets", "cosmergon.wad"), "-pov-theme", theme, "-pov-control", "-warp", "1", "1", "-pov-size", size]
    out = tempfile.mkdtemp(prefix="pov-fight-")
    try:
        proc = subprocess.run(cmd, input=data, text=True, env=dict(os.environ, POV_OUT=out, POV_EVERY="1000000"),
                              capture_output=True, check=True)
    finally:
        shutil.rmtree(out, ignore_errors=True)
    return float(re.search(r"work_ms=([\d.]+)", proc.stderr).group(1))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--frames", type=int, default=400)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--sizes", nargs="+", default=["672x324", "1280x800"])
    ap.add_argument("--old-bin")
    ap.add_argument("--old-theme")
    args = ap.parse_args()
    new_bin = os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless")
    work = tempfile.mkdtemp(prefix="pov-theme-")
    try:
        theme = os.path.join(work, "wueste.wad")
        with open(theme, "wb") as handle:
            handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
        builds = [("now", new_bin, theme, True)]
        if args.old_bin and args.old_theme:
            builds.append(("before", args.old_bin, args.old_theme, False))
        print("%d pictures per run, %d runs; ms per picture, mean (runs)" % (args.frames, args.repeat))
        for size in args.sizes:
            for scene in ("standing", "walking", "fighting", "shots"):
                for name, binary, theme_path, fight in builds:
                    if not fight and scene in ("fighting", "shots"):
                        continue
                    data = lines(scene, args.frames, fight)
                    runs = [run(binary, theme_path, data, size) for _ in range(args.repeat)]
                    print("%-9s %-9s %-7s %6.2f  (%s)" % (size, scene, name, sum(runs) / len(runs), ", ".join("%.2f" % r for r in runs)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
