#!/usr/bin/env python3
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""The pictures of the bunk's field (COSMERGON.md, "The bunk's field"): a see-through, crackling surface over the opening of a
bunk in which a marauder stands. Standard library only, deterministic, nothing from outside: every texel is computed here.

A picture is FIELD_W x FIELD_H texels (the masked path of the engine draws one texel to the unit upright and two along the edge:
a bunk's opening is 128 x 70 units), rows from the top, None = nothing there (the picture under it is seen unchanged). A texel is a
palette index of the field's own four entries (I_VEIL_A .. I_SPARK); ALPHA says how much of its colour replaces what lies under
it (in 256ths), so the body behind the field stays what it is, tinted. The pictures run as a loop: picture k + 1 follows picture
k, picture FRAMES - 1 is followed by picture 0, so nothing jumps.

    veil       the whole opening, two weights; a calm band of the heavier one drifts upwards, bent a little along the edge
    tracks     a few hair-thin faint threads from the top to the foot, each wandering a little, never in step
    pulses     on every track a short bright stretch travels along it, its head a spark
    rim        a thin glow on both sides and along the top, where the field is held
Nothing flashes: the weights of the whole picture are the same in every picture, only the places move.
"""

from __future__ import annotations

import math
import random

FIELD_W, FIELD_H = 256, 70         # texels; 2 to the unit along the edge, 1 upright (a bunk: 128 x 70 units)
FRAMES = 8                         # pictures of one loop
NAMES = tuple("POVFLD%d" % k for k in range(FRAMES))
I_VEIL_A, I_VEIL_B, I_THREAD, I_SPARK = 36, 37, 38, 39      # free entries of the theme's palette (make_theme.build_palette)
RAMP = (155, 252, 253, 254, 255)                             # five more free entries: cyans for the mix to land on
# colour of each index (RGB). The project's cyan is (0, 200, 255). The four texel indices are the pictures' codes, the ramp is
# the palette the engine can pick for a mix of the veil and what lies under it, from deep teal to a pale cyan. The palette of a
# theme has no cyan of its own (a theme's sky may be yellow): without the ramp every mix would land on a grey or a blue of the walls.
COLOURS = {I_VEIL_A: (0, 200, 255), I_VEIL_B: (0, 200, 255), I_THREAD: (64, 224, 255), I_SPARK: (232, 253, 255),
           155: (0, 70, 100), 252: (0, 118, 160), 253: (0, 160, 205), 254: (110, 226, 255), 255: (176, 242, 255)}
# the weight of a texel's colour in 256ths (255: it covers, a light); the body behind a veil must stay what it is
ALPHA = {I_VEIL_A: 56, I_VEIL_B: 104, I_THREAD: 255, I_SPARK: 255}
# how far a texel is a light and not tinted glass (0: its colour is dimmed on a dark ground and kept on a light one; 255: as it is)
SHINE = {I_VEIL_A: 0, I_VEIL_B: 60, I_THREAD: 255, I_SPARK: 255}
TRACKS = 7                         # threads across the opening (256 texels)
PULSE = (14, 26)                   # length of a travelling bright stretch, in rows
RIM_SIDE, RIM_TOP = 3, 2           # texels of the glow at the sides and along the top


def _track_x(k: int, y: int, spec: tuple, frames: int = FRAMES) -> float:
    """Where a thread lies at row y in picture k: a base column plus two waves whose phase runs round exactly once or twice in a
    loop (an integer number of turns), so the loop closes."""
    base, a1, f1, p1, a2, f2, p2, w1, w2 = spec
    t = k / frames
    return (base + a1 * math.sin(2 * math.pi * (f1 * y / FIELD_H + p1 + w1 * t))
            + a2 * math.sin(2 * math.pi * (f2 * y / FIELD_H + p2 + w2 * t)))


def _specs(seed: int) -> list[tuple]:
    rng = random.Random(seed)
    out = []
    for i in range(TRACKS):
        base = (i + 0.5) * FIELD_W / TRACKS + rng.uniform(-8, 8)
        out.append((base, rng.uniform(3, 7), rng.choice((0.5, 1.0, 1.5)), rng.random(), rng.uniform(1, 3), rng.choice((2.0, 3.0)),
                    rng.random(), rng.choice((-1, 1)), rng.choice((-2, 2, 3))))
    return out


def picture(k: int, seed: int = 20261203) -> list[list[int | None]]:
    """The k-th picture of the loop (0 <= k < FRAMES): FIELD_H rows of FIELD_W texels."""
    rng = random.Random(seed)
    grid: list[list[int | None]] = [[I_VEIL_A] * FIELD_W for _ in range(FIELD_H)]
    # the veil's calm band: its centre row climbs one period of the loop, two bands a picture, bent along the edge
    for y in range(FIELD_H):
        for x in range(FIELD_W):
            wave = math.sin(2 * math.pi * (2 * y / FIELD_H - k / FRAMES + 0.35 * math.sin(2 * math.pi * x / FIELD_W * 1.5 + 1.0)))
            if wave > 0.55:
                grid[y][x] = I_VEIL_B
    specs = _specs(seed)
    for i, spec in enumerate(specs):
        pulse_len = rng.randint(*PULSE)
        speed = rng.choice((1, 1, 2)) * rng.choice((-1, 1))          # turns of the pulse round the track in one loop
        phase = rng.random()
        for y in range(FIELD_H):
            x = int(round(_track_x(k, y, spec)))
            if 0 <= x < FIELD_W:
                grid[y][x] = I_VEIL_B if grid[y][x] == I_VEIL_A else grid[y][x]
                if x + 1 < FIELD_W:
                    grid[y][x + 1] = I_VEIL_B
        # the pulse: rows from head - pulse_len to head (the head moves along the track once in a loop, `speed` turns)
        head = (phase + speed * k / FRAMES) % 1.0 * (FIELD_H + pulse_len)
        for step in range(pulse_len + 1):
            y = int(head) - step
            if not 0 <= y < FIELD_H:
                continue
            x = int(round(_track_x(k, y, spec)))
            tone = I_SPARK if step <= 1 else I_THREAD
            for dx in ((0, 1, 2) if step > 1 else (0, 1)):
                if 0 <= x + dx < FIELD_W:
                    grid[y][x + dx] = tone
    # the rim: a glow at both sides and along the top, where the surface is held
    for y in range(FIELD_H):
        for x in range(RIM_SIDE):
            tone = I_THREAD if x == 0 else I_VEIL_B
            grid[y][x] = tone
            grid[y][FIELD_W - 1 - x] = tone
    for y in range(RIM_TOP):
        for x in range(FIELD_W):
            grid[y][x] = I_THREAD if y == 0 else I_VEIL_B
    return grid


def pictures(seed: int = 20261203) -> list[list[list[int | None]]]:
    return [picture(k, seed) for k in range(FRAMES)]
