#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Time per picture with and without the cast shadows (cos20 #1039, COSMERGON.md, "Shadows").

    make -C doomgeneric -f Makefile.headless
    python3 tools/measure_shadows.py [--frames 400] [--repeat 3] [--size 672x324]

The scene of tools/measure_size.py (cells, walls, towers; the camera walks and turns) plus a marauder, a monster and a bird, in the theme
`wueste`, with the sun of Hamburg on 21 June at 10:00 local time (high enough for shadows). Four runs a size, each the mean of `--repeat`:
  A  no `clock`                 the old sky, no shadows (what a bridge without the word gets)
  B  `clock`, `shadows 0`       the new sky, no shadows
  C  `clock`, `shadows 1`       the new sky and the shadows
  D  the same as C, the moon    (a night: 23:00 on 1 April, full moon at 23 degrees)
  E  the same as C, a `clock` line before every picture that moves the sun by 2.5 degrees: the map is built again every time (the worst case)
The bound is (C - B) / B <= 15 percent at 672 x 324. Standard library only.
"""

from __future__ import annotations

import argparse
import calendar
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_theme  # noqa: E402
import measure_size  # noqa: E402

THINGS = "thing 1 marauder 22.5 24.5 0\nthing 2 monster 26.5 27.5 270\nthing 3 bird 24.5 30.5 0\nthing 4 marauder 30.5 23.5 90\n"
DAY = calendar.timegm((2026, 6, 21, 8, 0, 0))
NIGHT = calendar.timegm((2026, 4, 1, 21, 0, 0))


def scene(frames: int, head: str) -> str:
    body = measure_size.lines(frames)
    first, rest = body.split("\n", 1)[0], body.split("\n", 1)[1]
    cells = []
    for line in body.split("\n"):
        if line.startswith("cell "):
            cells.append(line)
        else:
            break
    tail = body[len("\n".join(cells)) + 1:]
    return "\n".join(cells) + "\n" + THINGS + head + tail


def moving(text: str, start: int) -> str:
    out, n = [], 0
    for line in text.split("\n"):
        if line == "next":
            out.append("clock %d" % (start + 600 * n))
            n += 1
        out.append(line)
    return "\n".join(out)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--frames", type=int, default=400)
    ap.add_argument("--repeat", type=int, default=3)
    ap.add_argument("--size", default="672x324")
    args = ap.parse_args()
    work = tempfile.mkdtemp(prefix="pov-theme-")
    try:
        theme = os.path.join(work, "theme.wad")
        with open(theme, "wb") as handle:
            handle.write(make_theme.wad_bytes(make_theme.build_theme("wueste")))
        runs = (("A  no clock", ""), ("B  clock, shadows 0", "clock %d\nshadows 0\n" % DAY),
                ("C  clock, shadows 1", "clock %d\n" % DAY), ("D  moon, shadows 1", "clock %d\n" % NIGHT),
                ("E  sun moves every picture", "clock %d\n" % DAY))
        print("%d pictures per run, %d runs, %s; ms per picture without writing it" % (args.frames, args.repeat, args.size))
        results = {}
        for label, head in runs:
            data = scene(args.frames, head)
            if label[0] == "E":
                data = moving(data, DAY)
            rs = [measure_size.run(args.size, theme, data) for _ in range(args.repeat)]
            mean = sum(r[0] for r in rs) / len(rs)
            results[label[0]] = mean
            print("%-24s mean %6.2f   slowest %6.2f" % (label, mean, max(r[1] for r in rs)))
        print("shadows cost %+.1f percent (C against B), the new sky %+.1f percent (B against A), the moon %+.1f percent (D against B),"
              " a map built every picture %+.1f percent (E against B)"
              % (100 * (results["C"] / results["B"] - 1), 100 * (results["B"] / results["A"] - 1), 100 * (results["D"] / results["B"] - 1),
                 100 * (results["E"] / results["B"] - 1)))
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
