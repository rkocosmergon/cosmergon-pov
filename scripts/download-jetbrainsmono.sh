#!/usr/bin/env bash
# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
# Download JetBrains Mono (pinned version), verify SHA-256, extract JetBrainsMono-Regular.ttf and OFL.txt.
# The program reads no font file at run time: tools/make_hud_font.py turns this TTF into doomgeneric/pov_hud_font.h.
set -euo pipefail

VERSION="2.304"
URL="https://github.com/JetBrains/JetBrainsMono/releases/download/v${VERSION}/JetBrainsMono-${VERSION}.zip"
SHA256="6f6376c6ed2960ea8a963cd7387ec9d76e3f629125bc33d1fdcd7eb7012f7bbf"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEST="${ROOT}/assets/fonts"
WORK="$(mktemp -d)"
trap 'rm -rf "${WORK}"' EXIT

mkdir -p "${DEST}"
curl -fsSL -o "${WORK}/jetbrainsmono.zip" "${URL}"

ACTUAL="$(sha256sum "${WORK}/jetbrainsmono.zip" | cut -d' ' -f1)"
if [ "${ACTUAL}" != "${SHA256}" ]; then
    echo "download-jetbrainsmono: SHA-256 mismatch" >&2
    echo "  expected ${SHA256}" >&2
    echo "  actual   ${ACTUAL}" >&2
    exit 1
fi

python3 -I - "${WORK}/jetbrainsmono.zip" "${DEST}" <<'PY'
import sys, zipfile
archive, dest = sys.argv[1:3]
with zipfile.ZipFile(archive) as z:
    for member, name in (("fonts/ttf/JetBrainsMono-Regular.ttf", "JetBrainsMono-Regular.ttf"), ("OFL.txt", "OFL.txt")):
        with open(f"{dest}/{name}", "wb") as f:
            f.write(z.read(member))
PY
echo "download-jetbrainsmono: ok, JetBrains Mono ${VERSION} in ${DEST}"
