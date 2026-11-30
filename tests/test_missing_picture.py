# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""A theme brings its own sprite range, which replaces the IWAD's. Every sprite of the thing table (`s_thing_kind` in
`pov_control.c`) must have a picture in every theme with a sprite block, and a theme file built before a kind existed (a stale
file on a device) must not end the view: a thing without a picture is not drawn (`r_things.c`).

    python3 -m unittest tests.test_missing_picture

Standard library only; starts the headless binary like tests.test_rubble.
"""

import os
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import make_map  # noqa: E402
import make_theme  # noqa: E402
from tests import test_control as tc  # noqa: E402

SOURCE = os.path.join(ROOT, "doomgeneric", "pov_control.c")
WORK = tempfile.TemporaryDirectory()
MAP = os.path.join(WORK.name, "flat.wad")
KINDS = ("bomb", "mega_bomb", "mine")


def setUpModule():
    with open(MAP, "wb") as handle:
        handle.write(make_map.wad_bytes(make_map.build_map("flat")))


def tearDownModule():
    WORK.cleanup()


def table_sprites():
    """The sprite names of `s_thing_kind`, parsed out of the source: {kind: 'BAR1'}."""
    with open(SOURCE, encoding="utf-8") as handle:
        text = handle.read()
    body = text.split("s_thing_kind[] = {", 1)[1].split("};", 1)[0]
    found = dict(re.findall(r'\{\s*"(\w+)"\s*,\s*SPR_(\w{4})\s*,', body))
    assert len(found) >= 8, found
    return found


def sprite_block(lumps):
    names = [n for n, _ in lumps]
    return names[names.index("S_START") + 1:names.index("S_END")]


def run(theme_lumps, kind):
    path = os.path.join(WORK.name, "theme.wad")
    with open(path, "wb") as handle:
        handle.write(make_theme.wad_bytes(theme_lumps))
    cmd = tc.command(MAP) + ["-warp", "1", "1", "-pov-theme", path]
    with tempfile.TemporaryDirectory() as out:
        proc = subprocess.run(cmd, input=("thing 1 %s 27.5 24.5 180\nnext\n" % kind).encode("ascii"),
                              env=tc.engine_env(out), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=60)
    return proc.returncode, proc.stderr.decode("ascii", "replace")


class EveryThemePicture(unittest.TestCase):
    def test_every_sprite_of_the_thing_table_has_a_frame_in_every_theme_with_a_sprite_block(self):
        table = table_sprites()
        checked = 0
        for theme in sorted(make_theme.THEMES):
            lumps = make_theme.build_theme(theme)
            if "S_START" not in [n for n, _ in lumps]:
                continue
            block = sprite_block(lumps)
            for kind, sprite in table.items():
                self.assertTrue([n for n in block if n.startswith(sprite)], "%s: no picture of %s (%s)" % (theme, kind, sprite))
            checked += 1
        self.assertGreaterEqual(checked, 3, "wueste, blaustadt, gelbestadt have a sprite block")


class MissingPicture(unittest.TestCase):
    def test_a_theme_without_the_deployables_pictures_does_not_end_the_view(self):
        table = table_sprites()
        stale = [(n, d) for n, d in make_theme.build_theme("wueste") if n[:4] not in {table[k] for k in KINDS}]
        self.assertNotEqual(len(stale), len(make_theme.build_theme("wueste")))
        for kind in KINDS:
            rc, err = run(stale, kind)
            self.assertEqual(rc, 0, "%s: %s" % (kind, err[-300:]))
            self.assertNotIn("invalid sprite", err)

    def test_with_the_pictures_all_three_are_drawn_and_it_ends_normally(self):
        for kind in KINDS:
            rc, err = run(make_theme.build_theme("wueste"), kind)
            self.assertEqual(rc, 0, "%s: %s" % (kind, err[-300:]))


if __name__ == "__main__":
    unittest.main()
