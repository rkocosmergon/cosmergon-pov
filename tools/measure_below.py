#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Time per picture with 0, 1, 2 and 3 levels seen through holes (COSMERGON.md, "Holes and the levels below", "Measured").

    make -C doomgeneric -f Makefile.headless
    python3 tools/measure_below.py [--frames 200] [--repeat 3]

Scene: a hole of 7 x 6 cells ahead of the camera (about a quarter of the picture, the share is measured and printed), under it
on every level a few walls and towers and two things; the levels between hole and last level are holes all over. The camera turns a
little in every picture. Case 0 has no hole. Case n has holes on the levels 0 .. n-1 and the level n known (with its walls and
things). Prints ms per picture without writing it (the engine's `work_ms`). Standard library only.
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
import make_map  # noqa: E402
import make_theme  # noqa: E402

SIZES = ("672x324", "1280x800")
HOLE = (26, 32, 22, 27)           # x0, x1, y0, y1 (cells, inclusive)


def hole_cells(prefix: str) -> list[str]:
    x0, x1, y0, y1 = HOLE
    return ["%scell %d %d hole" % (prefix, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def level(k: int, holes: bool) -> list[str]:
    """The lines of level k (k = 0: the viewer's own level): a few walls and towers, two things, and the hole if wanted."""
    pre = "" if k == 0 else "below %d " % k
    out = []
    if holes and k == 0:
        out += hole_cells(pre)
    elif holes:
        # below the first hole the rays run on slantwise: a hole of the same size would let fewer and fewer of them through,
        # so the levels between are open everywhere and every level counted is really drawn
        out += ["%srow %d %s" % (pre, y, "H" * 48) for y in range(48)]
    out += ["%scell %d %d wall" % (pre, 28, 23), "%scell %d %d tower" % (pre, 29, 25), "%scell %d %d wall" % (pre, 30, 26)]
    out += ["%sthing 1 monster 31.5 24.5 180" % pre, "%sthing 2 marauder 30.5 23.5 90" % pre]
    return out


def lines(frames: int, levels: int) -> str:
    out = []
    if levels > 0:
        out += level(0, True)
        for k in range(1, levels + 1):
            out += level(k, k < levels)
    out.append("next")
    for i in range(frames):
        out += ["cam 24.5 24.5 %.2f" % (8 * math.sin(i / 15.0)), "next"]
    out.append("quit")
    return "\n".join(out) + "\n"


def command(theme: str | None, size: str, wad: str) -> list[str]:
    cmd = [os.path.join(ROOT, "doomgeneric", "cosmergon-pov-headless"), "-iwad",
           os.path.join(ROOT, "assets", "freedoom", "freedoom1.wad"), "-file", wad]
    if theme:
        cmd += ["-pov-theme", theme]
    return cmd + ["-pov-control", "-warp", "1", "1", "-pov-size", size, "-pov-rise", "0"]


def run(cmd: list[str], data: str) -> tuple[float, float]:
    out = tempfile.mkdtemp(prefix="pov-measure-")
    try:
        env = dict(os.environ, POV_OUT=out, POV_EVERY="1000000")
        proc = subprocess.run(cmd, input=data, text=True, env=env, capture_output=True, check=True)
    finally:
        shutil.rmtree(out, ignore_errors=True)
    assert "rejected=0" in proc.stderr, proc.stderr[-300:]
    m = re.search(r"work_ms=([\d.]+) worst_ms=([\d.]+)", proc.stderr)
    return float(m.group(1)), float(m.group(2))


def hole_share(cmd: list[str]) -> float:
    """The share of the picture that differs when the hole is there (the first picture of the case with one hole)."""
    shots = {}
    for label, levels in (("plain", 0), ("hole", 1)):
        out = tempfile.mkdtemp(prefix="pov-measure-")
        try:
            data = "\n".join(([] if levels == 0 else level(0, True)) + ["next", "quit"]) + "\n"
            subprocess.run(cmd, input=data, text=True, env=dict(os.environ, POV_OUT=out, POV_EVERY="1"),
                           capture_output=True, check=True)
            name = sorted(n for n in os.listdir(out) if n.endswith(".ppm"))[-1]
            with open(os.path.join(out, name), "rb") as handle:
                shots[label] = handle.read()
        finally:
            shutil.rmtree(out, ignore_errors=True)
    a, b = shots["plain"], shots["hole"]
    start = a.index(b"255\n") + 4
    n = (len(a) - start) // 3
    differing = sum(1 for i in range(start, len(a), 3) if a[i:i + 3] != b[i:i + 3])
    return differing / n


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--frames", type=int, default=200)
    ap.add_argument("--repeat", type=int, default=3)
    args = ap.parse_args()
    work = tempfile.mkdtemp(prefix="pov-below-")
    try:
        theme = os.path.join(work, "theme.wad")
        with open(theme, "wb") as handle:
            handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
        flat = os.path.join(work, "flat.wad")
        with open(flat, "wb") as handle:
            handle.write(make_map.wad_bytes(make_map.build_map("flat")))
        print("%d pictures per run, %d runs; ms per picture without writing it" % (args.frames, args.repeat))
        print("%-9s %-8s %-7s %-26s %8s %10s" % ("size", "theme", "levels", "", "mean", "slowest"))
        for size in SIZES:
            for name, path in (("none", None), ("wueste", theme)):
                cmd = command(path, size, flat)
                share = hole_share(cmd)
                base = None
                for levels in range(4):
                    runs = [run(cmd, lines(args.frames, levels)) for _ in range(args.repeat)]
                    mean = sum(r[0] for r in runs) / len(runs)
                    base = mean if base is None else base
                    note = "no hole" if levels == 0 else "hole %.0f%% of the picture, x%.2f" % (100 * share, mean / base)
                    print("%-9s %-8s %-7d %-26s %8.2f %10.2f" % (size, name, levels, note, mean, max(r[1] for r in runs)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
