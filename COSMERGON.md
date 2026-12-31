# cosmergon-pov

Fork of [ozkl/doomgeneric](https://github.com/ozkl/doomgeneric), upstream commit
`e257a09527062bfb986b6e5e0780839b6cbd5b71` (2026-10-11). Remote `upstream` points there.
License: GPL-2.0 (see `LICENSE`, unchanged).

## What this fork adds

- `doomgeneric/doomgeneric_headless.c`: platform layer without window, sound or input.
  Virtual clock (deterministic, as fast as the CPU allows), frames written as PPM (P6).
- `doomgeneric/Makefile.headless`: build without SDL and sound, output `cosmergon-pov-headless`.
- `scripts/download-freedoom.sh`: pinned, SHA-256 checked Freedoom download.
- `scripts/download-jetbrainsmono.sh`, `tools/make_hud_font.py`: the HUD font (JetBrains Mono, SIL OFL 1.1) and its generated tables ("HUD").
- `tools/ppm2png.py`: PPM to PNG (standard library only).
- `tools/theme_art.py`, `tools/make_theme.py`, `tools/theme_samples.py`: the themes and their samples ("Themes").
- `doomgeneric/pov_sky.c`, `tools/sky_art.py`, `tools/theme_day.py`, `tools/sky_samples.py`, `tests/test_sky.py`,
  `tests/test_world.py`: the sky as a place in the world: time of day, clouds with depth, neighbour cubes, haze ("The sky").
- `tools/measure_ink.py`, `tools/measure_far.py`, `tests/test_ink.py`: stroke thickness, reach of the floor strokes and the
  calm of the far floor ("Themes").
- `tests/test_headless.sh`: smoke test. `tests/run_limited.sh`: `run_limited <seconds> <command>`, a bounded wait with shell
  built-ins (macOS has no `timeout`; bash 3.2), exit 124 and a message when the limit is over.
- `scripts/build-sdl2-static.sh`, `.github/workflows/build-program.yml` (manual run only): the window program with SDL2 linked in
  statically for Linux x86_64, macOS arm64 and macOS x86_64, one archive per target as a run artifact, each with a build
  provenance attestation. A pre-release is made by hand from the artifacts of one run, unchanged; check an archive with
  `gh attestation verify cosmergon-pov-linux-x86_64.tar.gz --repo rkocosmergon/cosmergon-pov`.
  Local equivalent: `make -f Makefile.pov SDL2_CONFIG=<prefix>/bin/sdl2-config SDL2_STATIC=1`.
- `tests/test_size.py`, `tools/measure_size.py`: picture size (package P5, "Picture size" below).
- `tools/ring_art.py`, `tools/ring_samples.py`, `tools/measure_rim.py`, `tests/test_ring.py`: the field's rim, a ring of cells one storey high with bunks and shaft portals as recesses ("The field's rim").
- `tools/field_art.py`, `tools/field_samples.py`, `tests/test_field.py`: the bunk's field, a see-through crackling surface over the opening of a bunk in which a marauder stands (`R_DrawFieldColumn` in `doomgeneric/r_draw.c`, `field_update` in `pov_control.c`; "The bunk's field").
- `tests/test_rise.py`, `tools/rise_samples.py`, `tools/measure_rise.py`: cells rise out of the ground and sink into it ("Rise and sink").
- `assets/figures/`, `tools/figures.py`, `tools/make_figures.py`, `tests/test_figures.py`: the game's own figures as sprites of the themes ("Own figures").
- `tests/test_flight.py`, `tools/bird_samples.py`, `tools/measure_flight.py`: the bird beats its wings and swings while it moves and perches when it stands ("Flying and perching").
- `tests/test_below.py`, `tools/measure_below.py`: holes in the floor and the levels below them, seen through the holes ("Holes and the levels below").
- `tests/test_hole_edge.py`, `tools/hole_edge_samples.py`, `assets/surfaces/hole_*`: the pit of a hole, its broken face and the rim of lumps on it ("Holes and the levels below", "The pit, the break and the rim").
- `tools/make_effects.py`, `assets/effects/`, `assets/surfaces/plague_*`, `tests/test_effects.py`: the grey plague, the comet and the solar flare (cos20 #923, "Effects").
- `doomgeneric/pov_astro.c`, `doomgeneric/pov_shadow.c`, `tests/test_astro.py`, `tests/test_shadow.py`, `tools/measure_shadows.py`, `tools/shadow_samples.py`: where the sun and the moon stand for a time and a place, and the shadows they cast (cos20 #1039, "The sky and the shadows follow the clock", "Shadows").
- One upstream change: `doomgeneric/i_system.c` skips the zenity error dialog when
  `POV_NO_ERROR_DIALOG` is defined (set in `Makefile.headless`). The message still goes to stderr.

## Build and run

    bash scripts/download-freedoom.sh
    make -C doomgeneric -f Makefile.headless
    mkdir -p out
    POV_OUT=out POV_EVERY=35 POV_FRAMES=1400 \
      doomgeneric/cosmergon-pov-headless -iwad assets/freedoom/freedoom1.wad
    python3 tools/ppm2png.py out/frame-000035.ppm out/frame-000035.png

Environment: `POV_OUT` (required output directory), `POV_EVERY` (default 35), `POV_FRAMES` (default 700).

## Test

    bash tests/test_headless.sh

## Freedoom

Game data is [Freedoom](https://freedoom.github.io/) 0.13.0, licensed under the BSD 3-clause
license (`assets/freedoom/COPYING.txt` after download). The IWAD is not part of this repository.

The HUD font is JetBrains Mono 2.304 (SIL Open Font License 1.1, `LICENSE-JetBrainsMono.txt`); its tables are compiled in ("HUD").
No original Doom data is used.

## The fixed map (package P2)

One map `E1M1` in `assets/cosmergon.wad` (PWAD, not committed, generated), 48 x 48 grid cells.

- **Sector index = y * 48 + x** (x east, y north, both 0..47). Subsector index = sector index.
  Sector, subsector and cell number are the same number; the sector's floor height is the cell's height.
- Cell edge 128 units = 4 m (32 units per metre). Map spans -3072..3072 in x and y. Cell (x, y) covers
  x from -3072 + 128 x to -3072 + 128 (x + 1), same for y. All coordinates are 16-bit safe.
- Every cell edge is a two-sided line with the lower texture (`STARTAN3`) on both sides, upper and middle
  are `-`. The outer border is one-sided with `STONE3`. Floor flat `FLOOR4_8`, ceiling `F_SKY1`,
  light 200, ceiling 512 for every sector. One thing: the player start.
- Line index and side index are not a stable interface; use the sector index.
- `tools/pov_measures.py` holds the heights (`H_EMPTY` 0, `H_WALL` 64, `H_CELL` 128, `TOWER_SHAFT` 122,
  `TOWER_TOP` 147, `CEILING` 512, `EYE_HEIGHT` 41) with the source of each proportion. Floors must stay
  between 0 and `MAX_FLOOR` (147): a floor at or above the ceiling would make cell edges solid, and the
  limits below assume that only the outer border is solid.
- BSP: built directly from the grid (split the longer side in the middle along grid lines, a leaf is one
  cell with its four segs). Root is the last node. Blockmap: block size 128 = cell size, a line is listed in
  every block in which it has a stretch of positive length. REJECT is all zero.

### Generate and load

    python3 tools/make_map.py [--pattern flat|checker|full|random|stairs] [--seed N] \
        [--start X,Y,ANGLE] [--start-floor H] [-o assets/cosmergon.wad]
    POV_OUT=out POV_EVERY=70 POV_FRAMES=70 \
      doomgeneric/cosmergon-pov-headless -iwad assets/freedoom/freedoom1.wad \
        -file assets/cosmergon.wad -warp 1 1 </dev/null

`-warp 1 1` goes straight to the map (no title, no demo). The headless build never does the screen melt
(`POV_NO_WIPE`), so the first written frame already shows the map.

- `flat` (all heights 0) is the delivery state; the other patterns burn test heights into the sectors:
  `checker` (alternating 128 and 0), `full` (all 128), `random` (every height 0..147, seeded, a stress case),
  `stairs` (steps of 16 rising along x, restarting every 10 cells).
- `--start X,Y,ANGLE`: cell coordinates (0..48, default `24.5,24.5`, the centre of cell 24,24) and degrees,
  0 = east, 90 = north. The engine rounds the angle to multiples of 45, so other angles are refused.
- **The start cell is empty in every pattern** (`full` would otherwise put the player inside a block).
  Its floor is `--start-floor` (default 0). A start floor of 128 or more lets the eye (floor + 41) see the
  tops of 128-high cells.
- Heights burnt in are only for tests; P3 changes sector floors at run time.

### Renderer limits

The engine is built with fixed arrays. Overflow behaviour "before" is upstream. "After" is this fork:
every overflow ends in `I_Error` with a clear message before anything is written past an array. Upstream
values are kept behind `make -f Makefile.headless UPSTREAM_LIMITS=1` (own directory `build-headless-upstream`,
binary `cosmergon-pov-headless-upstream`); the raised values are in `r_defs.h` and `i_system.c`.
Highwater marks of one run are printed at exit (`headless: highwater ...`).

| Limit | Where (upstream) | Old | New | Derivation | Overflow before | Overflow now |
|---|---|---|---|---|---|---|
| `MAXDRAWSEGS` | r_defs.h:51, check r_segs.c:383 | 256 | 9408 (independent of the picture width) | 4704 lines (2*48*49); of each line's two segs at most one faces the viewer, so at most 4704 stored; factor 2 allows one split per seg (the only solid lines are the 192 border segs) | wall silently dropped (wrong picture) | `I_Error` |
| `MAXVISPLANES` | r_plane.c:45, checks :238 and :374 | 128 | 23424 (independent of the picture width; each plane now holds two 16 bit rows of 1280 entries, 5.1 kB: the array is 120 MB of address space, only the planes in use are touched) | `R_Subsector` finds at most 2 planes per subsector (2*2304) plus `R_CheckPlane` duplicates at most 2 per drawseg (2*9408) | `R_FindPlane`: `I_Error`; `R_CheckPlane` (r_plane.c:306): no check, wrote past the array | `I_Error` in both |
| `MAXOPENINGS` | r_plane.c:52, check :378 | 20480 (`SCREENWIDTH*64`) | 486400 (was 121600 for 320 wide) | a screen column is covered by at most 95 lines (47 + 47 inner + 1 border) x2 for rounding of column borders at shared vertices x2 for the top and bottom clip array copied per drawseg: 380 per column, times the widest picture `POV_MAX_W` 1280 (the bound is per column, so it scales with the width and with nothing else) | checked only at the end of the frame, after writing past the array | `I_Error` before each write (r_segs.c, `POV_NeedOpenings`) |
| `MAXSEGS` (solidsegs) | r_bsp.c:81 | 32 | 642 (was 162) | posts are separated by at least one column: at most `POV_MAX_W/2` = 640, plus 2 sentinels | no check, wrote past the array | `I_Error` (r_bsp.c, insertion) |
| zone memory | i_system.c:58-59 | 6 MiB | 24 MiB (9 until the themes with variants) | 6 MiB upstream plus this map's level data, which stays in the zone: 2.29 MiB (vertexes 19208, segs 516096, subsectors 36864, sectors 294912, lines 413952, sides 221184, nodes 119756, blockmap 27656 + links 18432, reject 663552, line lists 73728 bytes; struct sizes from `sizeof` in this build); a theme with variants adds 64 wall textures of 256 x 256 (a 64 KiB composite and two 34 KiB patches each, 8.5 MiB) and 52 flats of 64 KiB (3.4 MiB), purgeable but kept while in view | `Z_Malloc` ends in `I_Error` | unchanged (`I_Error`); `MIN_RAM` = `DEFAULT_RAM`, so a failed allocation says so |
| `MAXVISSPRITES` | r_things.h:25, r_things.c:322 | 128 | 512 (`256 + POV_MAX_SHOTS * (1 + POV_TRACE_SEGMENTS) + POV_COMETS * POV_COMET_PIECES + POV_BLASTS * POV_BLAST_PIECES + POV_DUST_PIECES`; 360 before the effects were counted, 256 before the fight) | one vissprite per thing in view (the control channel (P3) has at most 256 things (ids 0..255), the player is never linked into a sector), and per shot a flash and 12 pieces of a trace, 8 shots at most at a time; 4 comets of 8, 4 explosions of 20 and 40 pieces of collapse dust | extra sprites dropped (quietly) | `I_Error` |
| `MAXSPECIALCROSS`, `MAXINTERCEPTS` | p_local.h:155,219 | | | no special lines, no shooting, no input | | not reachable |
| `short` blockmap offsets | p_setup.c:84 (signed) | 32767 | | the lump has 13828 shorts; the generator refuses more than 32767 | | generator error |
| fixed-point distance | r_main.c `SlopeDiv` (`num<<3` in 32 bits) | | | deltas must stay below 8192 units; the map is 6144 wide | | not reachable |

High water of the worst measured views (`tests/test_map_render.sh`, 70 frames each): drawsegs 4474 (checker,
corner view over the diagonal), visplanes 1152 (same), openings 20593 (same; the old 20480 is too small by
113), solidsegs 3. Memory in use after 700 frames: 3.3 MB non-purgeable of 9 MiB. At the widest picture
(1280 x 800, both parities of the checker field, six views, `tests/test_size.py`): drawsegs 4582 of 9408,
visplanes 1152 of 23424, openings 83635 of 486400, solidsegs 3 of 642 (the openings grow with the width,
65 per column against the bound of 380).

Other upstream changes in this package: `d_main.c` (`POV_NO_WIPE`), `r_plane.h` (declarations),
`doomgeneric_headless.c` (prints the high water marks). Each is marked `// cosmergon-pov:`.

### Tests

    python3 -m unittest tests.test_make_map      # generator, standard library only
    bash tests/test_map_render.sh                # engine: every pattern x 3 views, plus the old-limits counter-check
    POV_PNG=1 bash tests/test_map_render.sh      # also writes out/map-<pattern>-<view>.png

## Control channel (package P3)

With `-pov-control` the engine only displays. The level (the fixed map) is loaded once; after that no
game tic runs: no thinkers, no input, no monsters, no status bar, no weapon, no menu, no wipe
(`pov_control.c`, switched in `d_main.c` under `POV_VIEW_ONLY`). Without the switch the build behaves
as before.

### Lines

Text lines on stdin, fields separated by blanks or tabs, at most 255 bytes, printable ASCII, LF or CRLF.
Coordinates are in cells of the 48 x 48 window: x to the east, y to the north, (0, 0) is the south-west
corner; angles in degrees, 0 = east, counter-clockwise.

| Line | Meaning | Limits |
|---|---|---|
| `cell <x> <y> <kind>` | kind of one cell: `empty`, `cell`, `wall`, `tower`, `own` (capability `own`), with the capability `ring` the kinds of the field's rim `ring`, `alcove`, `shaftlo`, `shafthi` ("The field's rim"), with the capability `hole` the kind `hole` ("Holes and the levels below"), and with the capability `rubble` the kinds `rubble`, `tower_down` ("Rubble") | x, y integers 0..47 |
| `row <y> <48 characters>` | a whole row, west to east: `.` empty, `#` cell, `=` wall, `T` tower, `O` own, and with the capability `ring` `R` ring, `K` alcove, `P` shaftlo, `Q` shafthi, with the capability `hole` `H` hole, and with the capability `rubble` `r` rubble, `u` tower_down | exactly 48 characters |
| `thing <id> <kind> <x> <y> <angle> [<z>]` | places or moves a thing: `marauder`, `loot`, and with the capability `kinds` `monster`, `bird`, `corpse` ("Thing kinds"), with the capability `deployable` `bomb`, `mega_bomb`, `mine` ("Deployables"); with the capability `fall` a sixth number, the height of its feet over the floor ("Falling") | id 0..255; 0 <= x, y < 48; angle within +-1,000,000; z integer -2048..128 |
| `throw <id> <x0> <y0> <ms>` | the thing flies from there to the place where it is, and lies there; capability `blast` ("Effects") | id of a thing that was placed (else rejected), x0 y0 as for `thing`, ms integer 100..5000 |
| `blast <x> <y> <n>` | an explosion on the ground of strength n (the number of bombs); capability `blast` ("Effects") | x y as for `thing`, n integer 1..9 |
| `gone <id>` | removes a thing (unknown id: nothing happens) | id 0..255 |
| `shot <id> <angle>` | the thing fires along the angle (a marauder: 300 ms of its fire look, a muzzle flash and a trace; a bird: 300 ms of its attack; a monster: 300 ms of its attack, three pictures, and the trace, no flash); capability `fight` ("Walking and fighting") | id of a thing that was placed (else rejected), angle as for `thing` |
| `hit <id>` | the thing is hit (a marauder: 250 ms of its hit look; the others show nothing new); capability `fight` | id of a thing that was placed (else rejected) |
| `cam <x> <y> <angle> [<z>]` | camera; the eye is 41 units above the floor of the cell it stands in; with the capability `fall` a fourth number, the height of the feet, the eye stands 41 over them ("Falling") | as `thing`; z integer -128..128 |
| `light <level>` | light level of all sectors | 0..255 |
| `next [n]` | draw n frames (default 1) with the state reached so far | 1..1,000,000 |
| `size <w> <h>` | picture size in points for the next frames, shown 1 : 1 (see "Picture size") | w integer 160..1280, h integer 100..800 |
| `daytime <minutes>` | time of day in the sender's local time, minutes since midnight; only a theme with a sky reacts ("The sky"); default 720 (noon) | integer 0..1439 |
| `clock <unix_utc_seconds>` | the time, as seconds since 1970-01-01 UTC: from now on the sun and the moon stand where the astronomy puts them for this time and the place of `place`, the key of the day follows the sun's height, and the shadows have their light ("The sky and the shadows follow the clock"). Without the line everything is as before (`daytime`, the fixed arc, no shadows); capability `clock` | integer 0..4,102,444,800 (the year 2100) |
| `place <latitude> <longitude>` | where on earth the view is: decimal degrees, north and east positive; default Hamburg, 53.5511 9.9937; only a program with a `clock` shows a difference; capability `clock` | latitude -90..90, longitude -180..180 |
| `shadows <0\|1>` | the cast shadows off or on (default 1; they need a `clock`); capability `shadows` | 0 or 1 |
| `clouds <seconds>` | the world time of the clouds; only a theme with a sky reacts | integer 0..10,000,000 |
| `world <cube_x> <cube_y> <cube_z> <level> <dim>`, `cube <id> <cube_x> <cube_y> <cube_z> <dim>`, `nocube <id>` | where the field lies in the world and the neighbour cubes ("The sky") | see there |
| `origin <x> <y>` | world coordinates of cell 0, 0 of the window (default 0 0); the look of a cell follows its world position (see "Themes"). The cell lines keep using window coordinates | x, y integers within +-1,000,000 |
| `shaft <x> <y> <h>` | the floor of a shaft, in units; both cells of the shaft; capability `shaft` ("The field's rim") | x, y 0..47, h integer -512..100 |
| `below <k> row <y> <48 characters>`, `below <k> cell <x> <y> <kind>`, `below <k> thing <id> <kind> <x> <y> <angle>`, `below <k> gone <id>`, `below <k> clear` | the level k storeys under the viewer's: the same lines as for the viewer's level, one level at a time; capability `below` ("Holes and the levels below") | k integer 1..16, the rest as for the line without `below` |
| `plague <x> <y> <mask>` | the plague on a square of the window: bit 0 the floor, bit 1 the block standing on it; mask 0 = gone; capability `plague` ("Effects") | x, y 0..47, mask 0..3 |
| `flare <s>` | the solar flare: the share still to run, 0 = none; capability `flare` ("Effects") | s integer 0..1000 |
| `comet <id> <x0> <y0> <z0> <x1> <y1> <z1> <ms>`, `comet <id> end` | a comet flies from (x0, y0, z0) to (x1, y1, z1) in `ms`, or is taken away; capability `comet` ("Effects") | id 1..23 of a-z 0-9 _ -; x, y within +-100000 (squares, may lie outside the window), z within +-1000 (storeys over the camera's), ms 1..600000 |
| `quit` | end | |

A line that is not exactly one of these is rejected as a whole, counted, and changes nothing; the first
20 reasons go to stderr. At the end stderr carries `control: lines=<n> rejected=<m>`. No input ends the
program with an error: tests feed 20,000 random valid lines, every class of invalid line, and noise
(`tests/test_control.py`, also under AddressSanitizer and UBSan).

The plan named `floor <x> <y> <height>`. Built is `cell` with a kind: the kind fixes height, wall texture
and floor flat together (table `s_kind` in `pov_control.c`), so a writer cannot send a height the limits
were not derived for. Heights equal `tools/pov_measures.py` (the test compares both files).

### Reading

Blocking (default): the engine reads until `next`, `quit` or end of input, so the frames depend only on
the input (same input, same bytes; chunking of the pipe does not matter). Live (`POV_CONTROL_LIVE=1`):
reading never blocks, a frame is drawn every tick; this is how a window platform reads. The platform
supplies `DG_ControlRead()`.

### Headless output

With `-pov-control` the headless build writes every frame (`POV_EVERY` default 1) and has no frame limit.
A frame is 768 kB (3 MB at 1280 x 800): a run with thousands of frames needs `POV_EVERY` or `POV_FRAMES`. On 2026-11-20 two
such runs wrote 3.8 GB into a RAM-backed `/tmp` and the machine killed the session; the long test now
writes every 64th frame.

### Upstream changes

`d_main.c` (tick and start), `r_things.c` (no weapon; vissprite overflow is an error; 64-bit compare in
`R_ProjectSprite`, an overflow of `tz << 2` found by UBSan; a sprite point covers a hole point, `R_DrawMaskedColumn`), `r_things.h` (limit 256 plus the shots, `r_defs.h` the overlay fields of a vissprite; the overlay of a shot, "Walking and fighting"),
and for the holes ("Holes and the levels below") `r_plane.c` (`R_MapPlane`, `R_DrawPlanes`), `r_draw.c`, `r_draw.h`, `i_video.c`, `i_video.h`; for the bunk's field ("The bunk's field") `r_segs.c` (`R_RenderMaskedSegRange`), `r_draw.c`, `r_draw.h`, `i_video.c` (`I_SetPalette`). Each is marked
`// cosmergon-pov:`.

### Tests

    python3 -m unittest tests.test_control
    make -C doomgeneric -f Makefile.headless SANITIZE=1
    POV_SANITIZED=1 POV_BIN=$PWD/doomgeneric/cosmergon-pov-headless-sanitize python3 -m unittest tests.test_control

### Thing kinds

A thing is placed by `thing <id> <kind> <x> <y> <angle>`; a new line with the same id moves it and may change its kind
(no `gone` needed: sprite, frame and height are taken anew). With a theme the sprites are the game's own figures ("Own figures");
without one they are Freedoom's and stand in (table `s_thing_kind`: name, sprite, frame, lift).

| Kind | Sprite | Body | Height |
|---|---|---|---|
| `marauder` | `TROO` A (8 rotations, shows the facing) | radius 0.6 m | on the floor |
| `loot` | `BPAK` A | | on the floor |
| `monster` | `BOSS` A (8 rotations) | radius 0.9 m, the largest | on the floor |
| `bird` | `HEAD` A..D (8 rotations; A only without a theme) | radius 0.8 m | flies while its position changes: origin 40 units over the floor, swinging by 6 units, wings beating; perches on the floor when it stands ("Flying and perching") |
| `corpse` | `POL5` A (a pool of blood without a theme; a fallen marauder with one), one look | lies | on the floor, does not turn: the angle (always 0 from the bridge) changes nothing |
| `bomb` | `BAR1` A (the barrel without a theme), one look | 26 x 26 points (true to scale 0.4 m, drawn twice as large) | on the floor, does not turn |
| `mega_bomb` | `FCAN` A (the burning barrel without a theme), one look | 37 x 34 points (twice as large) | on the floor, does not turn |
| `mine` | `SMIT` A (the stalagmite without a theme), one look | 36 x 15 points (twice as large) | on the floor, does not turn |

Every thing's z follows the floor of its cell in every drawn frame (`commit()`), a floating one adds its lift, so a bird over
a rising or sinking cell rises and sinks with it (a bird that stands is on that floor, see "Flying and perching"). An unknown kind is rejected as before; ids 0..255 and the limit of things
are unchanged.

## Capabilities

The file `capabilities` next to the program (built by `make -f Makefile.headless` or `-f Makefile.pov` from
`doomgeneric/pov_capabilities.txt`, one word a line) lists the control lines newer than the first set that this build accepts:

| Word | Lines |
|---|---|
| `own` | kind `own`, row character `O` |
| `origin` | `origin <x> <y>` |
| `daytime` | `daytime <minutes>` |
| `clock` | `clock <unix_utc_seconds>`, `place <latitude> <longitude>` ("The sky and the shadows follow the clock") |
| `shadows` | `shadows <0\|1>` ("Shadows"); a program built with `NO_SHADOWS=1` lacks the word |
| `clouds` | `clouds <seconds>` |
| `world` | `world`, `cube`, `nocube` |
| `kinds` | the thing kinds `monster`, `bird`, `corpse` |
| `ring` | the cell kinds `ring`, `alcove`, `shaftlo`, `shafthi`, the row characters `R`, `K`, `P`, `Q` ("The field's rim") |
| `shaft` | `shaft <x> <y> <height>` ("The field's rim") |
| `rubble` | the cell kinds `rubble`, `tower_down`, the row characters `r`, `u` ("Rubble") |
| `deployable` | the thing kinds `bomb`, `mega_bomb`, `mine` ("Deployables") |
| `hole` | the cell kind `hole`, the row character `H` ("Holes and the levels below") |
| `door` | the cell kind `door`, the row character `D` ("Doors") |
| `gate` | the cell kind `door_open`, the row character `d`: a door whose gate sinks into the floor ("Doors") |
| `below` | `below <k> row`, `below <k> cell`, `below <k> thing`, `below <k> gone`, `below <k> clear` ("Holes and the levels below") |
| `fight` | `shot <id> <angle>`, `hit <id>`; the marauder's walking cycle needs no line but belongs to the word ("Walking and fighting") |
| `fall` | the optional last number of `cam` and `thing`, the height of the feet ("Falling") |
| `plague` | `plague <x> <y> <mask>` ("Effects") |
| `flare` | `flare <s>` ("Effects") |
| `comet` | `comet <id> ...`, `comet <id> end` ("Effects") |
| `blast` | `blast <x> <y> <n>`, `throw <id> <x0> <y0> <ms>` ("Effects"); the dust of a collapse needs no line but belongs to the word |
| `hud` | `hud do <text>`, `hud on <text>`, `hud where <text>`, `hud say <text>` ("HUD"; the lines are drawn only by a program that also lists `hudtext`) |
| `hudtext` | the same lines, drawn as readable text in true colour, and `hud rows <n>`, `hud colours <rrggbb> <rrggbb>`; `hud say` replaces the mission line for 6 s ("HUD") |

**A bridge sends the lines of a word only when the word is in that file** (a missing file: none of them). An older program
rejects such a line as a whole (counted, harmless), but the picture would lack what the line means. `tests/test_kinds.py` holds
file and code together: each word has a probe (its lines are accepted, `rejected=0`), and a word without a probe or a probe
without a word fails the test. A new line type gets its word, its probe and its row here in the same change.

## The window (package P4)

`doomgeneric_pov.c` (SDL2, no sound, no SDL2_mixer), built with `make -f Makefile.pov` where SDL2 is
installed (the device; `sdl2-compat` works). The engine's objects are listed once in `pov_sources.mk`
for both makefiles; `pov_stdin.c` reads the control input for both platform layers.

- Only `-pov-control`; no keyboard, no mouse, no dialog. App id / window class `com.cosmergon.pov`.
- Without `-iwad` the program takes `freedoom1.wad` and `cosmergon.wad` from the folder it lies in.
- `POV_FPS` steps a second (default 35). A step draws only when a line changed something, once at
  the start, and shows the last picture again when the window is uncovered or resized.
- Headless live mode (`POV_CONTROL_LIVE=1`) runs on the monotonic clock like the window: a tick is due every `POV_LIVE_MS` real
  milliseconds and the pause is only the wait until then, so a slow sleep does not stretch the program's time. The last
  stderr line of `finish()` reports `ticks` and `ticks_per_s`.
- At the end stderr carries frames, work per frame, the slowest frame and the share spent handing
  the picture to the window system.
- The picture has the size of the window, one point a pixel, and follows a resize ("Picture size").

### Measured on the device (2026-11-20, 4 cores, 1440 x 900 at 60 Hz, Hyprland 0.56.2, window 640 x 400)

Percent of one core, CPU time from `/proc/<pid>/stat`. The compositor alone, without the window: 4.80
(600 s). Scene: `tools/pov_walk.py` (a third of the squares built on, 8 marauders, camera walking).

| Run | Pictures a second | Program | Compositor | Added by the window |
|---|---|---|---|---|
| 600 s, every step drawn | 35 | 21.65 | 9.52 | 26.4 |
| 45 s, every step drawn | 20 | 12.21 | 7.57 | 15.0 |
| 45 s, every step drawn | 12 | 7.43 | 6.88 | 9.5 |
| 45 s, every step drawn, software renderer | 35 | 23.38 | 9.50 | 28.1 |
| 45 s, drawn on change, writer at 35 lines a second | 35 | 21.26 | 9.52 | 26.0 |
| 45 s, drawn on change, writer at 8 | 8 | 4.45 | 6.24 | 5.9 |
| 45 s, drawn on change, writer at 5 | 5 | 3.31 | 5.69 | 4.2 |

A picture costs about 6 ms, half of it the engine, half the hand-over to the window system; the slowest
of 20,997 pictures took 16.9 ms, 10 took longer than half a step (14.3 ms). The cost is the number of
pictures: that is why a step without a change draws nothing. The dashboard's view steps 5 to 8 times a
second. Tools: `tools/measure_device.sh`, `tools/probe_device.sh`.

## Themes (looks)

A theme is a PWAD made by `tools/make_theme.py` (themes are data in its `THEMES` table): palette, no
dimming with distance, flat wall textures per kind and direction, floors, a sky, and a `POVTHEME` lump
(outline switch, light level, class and rank per colour index). Without a theme nothing changes.

    python3 tools/make_theme.py gelbestadt -o assets/theme-gelbestadt.wad
    doomgeneric/cosmergon-pov-headless -iwad assets/freedoom/freedoom1.wad -file assets/cosmergon.wad \
        -pov-theme assets/theme-gelbestadt.wad -pov-control -warp 1 1 < scene.txt

- `-pov-theme <file>` adds the PWAD after the map; its lumps win. Its own `F_START..F_END` replaces the
  IWAD's flat range (so only the six flats of the theme exist) and its `TEXTURE1`/`PNAMES` replace the
  IWAD's textures; the IWAD's `TEXTURE2` is replaced by an empty one.
- The theme's colours are shown exactly (no gamma table, `pov_gamma_off` in `i_video.c`).
- Outline pass (`pov_control.c`, `outline_pass`): on the finished 8-bit picture (its own size, one point a
  pixel; at the default 320 x 200 shown at 2 x), one point in the outline colour where two neighbours are different surfaces, on the side of the lower
  rank (a surface keeps its area). Sky gradient indices are one class: no lines in the sky. Wall pixels
  carry the id of their wall plane (`pov_wall_id`, `r_segs.c`/`r_draw.c`): collinear cell edges are one
  plane, two planes at different distances get a line even where their colour is equal.
- **Surfaces with life (package P6).** Every kind has several looks and the floor too; the pictures are drawn by
  `tools/theme_art.py` (standard library, deterministic, nothing outside) and are the same in every theme (made of
  palette indices; the theme only gives them colours). A wall texture is 256 x 256 texels over a cell edge of 128
  units, a floor flat 256 x 256 over one cell: two texels to the unit (`pov_tex_dshift`, `pov_flat_dshift`, lump `POVX`).
  - Variants: cell sides 10, own sides 8, wall sides 8, tower sides 6 (each in the east/west and the north/south
    shade), ground 8 interiors x 4 edge states (a joint on the west edge, on the south edge, both, none), tops of
    cell 6, own 4, wall 5, tower 4. A kind lists 16 weighted slots (`POVX`): the calm looks occur twice, the dense ones
    once, so most faces are quiet and a few are nests.
  - Choice: hash of the WORLD position of the cell (`origin` + window coordinates), the kind and the side
    (`cell_hash`, murmur3 finaliser, `pov_control.c`): the four sides of a block may differ. An edge of the ground
    has a joint or not by the hash of the edge, whichever cell is next to it. `origin <x> <y>` moves the world
    position of the window (the SDK shifts the window by whole cells and sends the lines again): the looks of all
    cells are assigned again; a cell keeps its look wherever it lies in the window (`tests.test_theme.Variants`).
  - Forms (second channel for colour blindness): cell = machine/building block (plate joints, tinted plates, rivets,
    vents, hatch, porthole, window rows, pipes, ducts, ladders, labels, hazard marks, lamps, dials, hatched recesses,
    rails, grilles, spalls, stains);
    own = the same family in the accent colour with a framed plate and a diamond in every variant, on the top too;
    wall = ashlar blocks in two or three courses under a coping band (slits, gratings, plaques); tower = a shaft
    with a cornice, plate courses with staggered joints, window rows with sills, bands in their own colour, a pipe or
    ladder and a framed double door at the foot (the lowest 19 units show the top rows of the texture again: a
    plinth). Ground = plates (tinted, a few light), wide joints (some through the whole cell), covers, hatches,
    channels, hatching along a joint, cracks, stains, and litter with a contour (paper, crates, cans, rubble).
  - Colours: a role has at most three stages (surface, shade, fleck) plus navy for the lines; no grey, no gradient.
    A fleck is an index of the same outline class as its surface: no outline around it (`theme_lump`). The tower has a
    strong colour of its own (violet, bands in yellow); the own cell keeps its framed diamond.
  - Strokes are navy twin indices of the colour they lie on, three widths drawn into the texture: fine (1 texel), core
    (2 texels, medium things: vents, frames of small parts) and wide (4 texels = 2 units: joints between plates, frames
    of windows and doors, courses). Each folds into the surface in the COLORMAP (`FOLD_Q` in `make_theme.py`; a row is
    about 1280 / distance below the start row): fine 80 units (floor) / 160 (walls), core 128 / 320, wide 640 / 640.
    Small flecks (small stains, scraps, window panes) use a second index that the COLORMAP maps to the surface from 128
    (floor) and 320 (walls) units on, so that no speck flickers when the camera moves. The tints of the ground
    (`I_GROUND_SHADE`, `I_GROUND_LIGHT`) fold into the ground from 427 units (`FAR_Q`): far away the floor is one calm
    plane, only big plates keep their tint to there (a tint on a plate under 100 texels uses the small index).
  - **Thin lines near, long lines far (the thinning pass).** A texel is up to 5 points near a block, so a stroke
    drawn into the texture would be thicker than the outline (measured before: median 2 / 2 / 2 points at 672 wide and
    5 / 3 / 3 at 1280 at 64 / 128 / 256 units, `tools/measure_ink.py`). `ink_pass` (`pov_control.c`, lump `POVINK`)
    runs on the finished picture before the outline pass and keeps of every stroke only the width of the outline (1
    point, 2 from 901 wide): the top rows of a horizontal stroke, the left columns of an upright or slanted one, both
    where strokes cross; the other points are set back to the colour under the stroke (`POVINK` lists, per stroke
    index, that colour). After: median and 99th percentile 1 point at 672 and 2 at 1280 at every distance. Because
    the width in the picture no longer decides the weight, a stroke can be drawn wide, and a wide stroke is a line that
    stays about a point wide to 640 units. Floor strokes that run across the view and are no thicker than the outline
    are dropped whole (a joint across the view is thinner than a point row beyond about 115 units: it would come and go
    with every step of the camera); so are single specks. Only strokes that run into the depth reach far (1559 floor
    stroke points between 150 and 400 units over three viewpoints at 672 x 324, before: none). A theme without `POVINK`
    draws as before.
  - Why 2 texels to the unit: measured at 672 x 324 a unit is 2.62 points at 128 units, 1.30 at 256; at 1280 x 640 it
    is 4.99 and 2.49. One texel a unit would make a wide stroke thinner than a point from 128 units on at 672. The
    joints on a cell edge of the ground are decided by `ground_edges` (`pov_control.c`): a joint runs along a line of
    cells (four share the decision) and a zone of 4 x 4 cells says how many lines it has: calm zones and dense ones.
  - Engine: `R_DrawColumnTall` (rows masked with 255) for walls, `R_DrawSpanFine` takes the flat geometry from
    `pov_flat_bits` / `pov_flat_dshift`; `r_segs.c` scales the texture column, the row start and the step by
    `pov_tex_dshift`. Without a theme, or with a theme without `POVX`, nothing changes (hashes of the pictures of
    `81fb3a0` are a test).
- Kind `own` (row character `O`): a cell of the viewer's own, same height as `cell`.
- The kinds of the field's rim have faces of their own ("The field's rim").
- Sprites (things): a theme brings the game's own figures in its palette ("Own figures"). Without a theme the IWAD's stand in (`tools/kinds_samples.py` draws both).
- Upstream fixes needed by a theme (marked `// cosmergon-pov:`): `p_spec.c` (an animated flat that the
  theme's flat range does not hold made `flattranslation[]` writes land in the zone and corrupt lumps),
  `p_switch.c` (switch textures missing from a theme are skipped).
- Samples: `python3 tools/theme_samples.py` writes `out/muster/` (nine pictures, the comparison and the
  overview); `--size 672x324` the same in that size with the size in every file name, `--fine` writes
  672 x 324 and 1280 x 640 to `out/muster-fein/`, `--detail` writes `out/muster-detail/` (six viewpoints in A and B,
  both sizes, the overview of A/B/C and the texture sheets). Tests: `python3 -m unittest tests.test_theme tests.test_ink`.

## The field's rim

The edge of the field is a ring of cells around it, one cell thick (indices -1 and `dim`), **one storey high (4 m = 128 units)**; built
walls inside the field stay half high (64). The program draws what a bridge tells it, cell by cell, in the four kinds
below; **where** a bunk or a portal sits, the bridge computes from `dim` by the rules of the concept (the concept owns the numbers:
`konzept-wand-kojen-schacht-2026-08-02.md`, sections 2.1 to 2.5).

| Kind | Row | Meaning | Floor | Ceiling |
|---|---|---|---|---|
| `ring` | `R` | a plain stretch of the ring (and the four corners): a solid wall | 128 | the sky |
| `alcove` | `K` | a bunk (16 a wall: position `i * spacing + spacing // 2`, `spacing = dim // 16`) | 0 | 70 (2.2 m) |
| `shaftlo` | `P` | the first of the two cells of a shaft (positions 1 and 2 of a wall) | `shaft` line, default 0 | 109 (3.4 m) |
| `shafthi` | `Q` | the second of them | as the first | 109 |

**Built, not drawn.** A bunk is the whole ring cell hollowed out (4 m wide, 4 m deep, the server's own measure: its body stands in
the middle of the cell, `marauder_home.py`): a real recess with five inner faces. The floor is the ground of the field (flat of
the empty cell, the lightest), the ceiling a flat of its own at 70 units, the three walls are the faces of the two neighbours
in the ring and of the cell behind it. The wall over the opening stays up to the 4 m of the rim: the engine draws the upper wall of a
line whose back ceiling is under 128 up to 128 and no higher (`r_segs.c`, `POV_CAP`; the sky shows above it). A shaft is the same
with a ceiling of 109 and a floor that the bridge sets: both cells open, 8 m wide, 3.4 m high; its lintel (the top 19 units of the
face over the opening) and the walls inside it (the two neighbours in the ring and the sill under the opening) are gold, the
back wall is the rim. The ceiling of a shaft stays where it is while the floor moves (a sector has one ceiling; so the shaft is a
room that deepens, not one that is open above).

**The back.** Nothing exists beyond the rim, so the cell behind a bunk or a shaft cell (the one on the side away from the field)
is raised to the height of the rim and looks like it, whatever the bridge sent for it (`eff_kind` in `pov_control.c`; the bridge
sends `empty` there, as before, and the program keeps it up while the recess stands). Which side the field lies on is derived from
`world` (the field's `dim`) and `origin` (the world coordinate of window cell 0, 0; the bridge's world x is the field's x and its
world y the field's y negated): the rim is the world column -1 (the field lies east) and `dim` (west), the world row 1 (south) and
`-dim` (north). A recess that does not lie on the rim by this rule (no `world` sent: `dim` is 128 by default) has no back wall: it is
open on both sides. The bridge sends `world` before the rows, and again when the field changes; the program redoes all backs when
`world` or `origin` arrives.

**The shaft's floor.** New line `shaft <x> <y> <height>`: x, y a cell of a shaft (either), height the floor in whole units,
-512..100 (a storey is 128; 0 is the floor of the field). Both cells of the shaft (the neighbour of the other kind `shaftlo` /
`shafthi`) take it and glide to it like a cell rises (the same speed: 128 units in 1.2 s, smoothstep; `-pov-rise 0` jumps). A line for a
cell that is no shaft is remembered and has no effect until a shaft stands there. `origin` (a window set anew) forgets all floors
(0): the bridge sends `shaft` again after the rows. A camera or a thing in a shaft rides on its floor like on any cell. Capability
word `shaft`.

`shaftlo` is the cell with the **lower world coordinate along the wall** (x along the walls at the south and north ends of the field,
y along those at the west and east ends); the two halves are equal now (the gold is the same for both). A shaft beats a bunk on the
same cell (a field of 32 cells: position 1 is both). The same height travel (rise and sink), the same looks chosen from the world position.
Two cells that are both open and touch (a field of 32: the bunk at position 3 next to the shaft cell 2) are open to each other, since a
sector has no thin wall.

- Faces: `tools/ring_art.py`, variants: ring 4, bunk 4 (the same faces as the ring: the lintel and the inside), shaft 1 (gold all over).
  Slots and choice by the hash of the world position of the cell as for every kind.
- Theme lump `POVRING` (optional, 1032 bytes, unchanged): `POVE`, version 1, 3 reserved bytes, then for ring, alcove, the left and the right half of a
  portal (the gold) 16 slots of two wall texture names (east/west, north/south). **A theme without the lump draws the ring like
  a wall, one storey high**, and a bunk and a shaft without the gold, with the wall's faces. An older program ignores the lump.
- Without the capability: a program without the word `ring` in `capabilities` rejects the four kind names and the four row characters as a
  whole (counted, harmless); a program without `shaft` rejects the `shaft` line.
- The ring's tops are the wall's tops (seen only from a block, eye above 128); from above, a recess is a hole in the top (no top face over it).
- The window's own border (the smooth wall at the edge of the 48 x 48 window, the colour `border`) is not part of this: it stays.
- Samples: `python3 tools/ring_samples.py [--size 672x324] [--dim 32]` writes `out/muster-rand/rand-<A|B|C>-<koje-frontal|wand-schraeg|aus-der-koje|schacht-schraeg|schacht-innen|ecke|schacht-tief>-<size>.png`
  (what the bridge sends for a field of `dim`: `world`, `origin`, the rows, a few cells inside, the shaft floor at half height in `schacht-innen`).
- Measure: `python3 tools/measure_rim.py [--bin ...]`.
- Tests: `python3 -m unittest tests.test_ring tests.test_kinds`.

## The bunk's field

A bunk (`alcove`) in which a marauder stands has a **see-through, crackling surface over its opening** towards the field (the
force field of the bunk: the sleeper is held in it). Nothing is sent for it: no line, no capability. The program derives it, and a
theme brings the pictures; without them (an older theme) nothing is drawn and nothing else changes.

- **Occupied** is a bunk in whose cell lies the position of a thing of the kind `marauder` (any `thing` line of it, `x`, `y` in
  cells: the cell of the position, `field_update`). Worked out anew in every frame from the things as they are then, so a `thing` that moves
  in or out, a `gone`, a changed kind (`loot` instead of `marauder`) or a changed cell (`cell ... ring` over the bunk) changes the field
  with the next frame; in live mode a picture is due when a bunk that may be in view changed or its picture of the loop is next. A marauder in the
  field cell before the bunk, beside it, or a `monster`, `loot`, `bird`, `corpse` in the bunk, gives no field.
- **Where.** The line between the bunk and its neighbour towards the field (`s_open`, the direction that "The field's rim" derives from
  `world` and `origin`; without `world` the bunk has no known opening and shows no field), on both sides, as the middle texture of both
  sidedefs, over the whole opening (floor to the bunk's ceiling, 70 units) and across the whole cell edge (128 units). It is the same way
  as the gate of a door ("Doors"): drawn, seen through, stops nothing. Only if the neighbour is open ground (`empty`).
- **The own bunk.** The camera is no thing. A bunk in which the camera stands shows a field only if a `thing` of the kind `marauder`
  stands in that cell as well (a bridge that sends the viewer's own body does that); then the field is seen from inside, with the same
  surface. Without such a thing the own bunk has none.
- **See-through: a mixing table and a column drawer of its own.** The engine's masked textures know only "a point or none". Here a
  texel of the field is mixed into the picture under it: `R_DrawFieldColumn` (`r_draw.c`, chosen in `R_RenderMaskedSegRange` for the
  textures of the field) sets, for every texel with a weight, `pov_field_tab[texel][what is there]`. The table (256 x 256, `field_table`) is made
  from the palette that is set (`I_SetPalette` tells `POV_FieldPalette`; made again after every palette change, so the time of day
  is followed): for each texel colour and each colour under it the nearest palette index to the mix. Integer arithmetic, no random:
  the same input gives the same bytes.
  - weight (256ths) and **shine** per texel index (lump below): glass (shine 0) is dimmed over a dark ground and kept over a light
    one (0.4 .. 1.2 of its colour by the luminance of what is under it), so a tint stays a tint; a light (shine 255) keeps its colour. A
    weight of 255 covers (a thread, a spark).
  - Candidates for the result: every colour of the palette except the colours of lines (the outline pass owns them), strokes of
    the thinning pass and unused entries (magenta). The theme keeps **nine free entries** for the field (`field_art.COLOURS`), among
    them a ramp of five cyans: a theme's palette has none of its own (the sky of B is yellow), without the ramp every mix would land on a grey.
  - The field adds **no line**: the outline pass reads, for a point under the field, the colour that was there before (`pov_veil`,
    1 + the index, set where the first veil lies), so a body behind the field keeps its outline and the field makes none of its own.
  - The levels below ("Holes and the levels below") show no field (`pov_veil` is NULL for their passes: the field of the viewer's own
    level only).
  - Limits: a field stays as bright as it is at any distance (no haze: it shines); two fields in a line (looking through two bunks) mix twice;
    the strokes of a texture under the field (the navy joints) are not thinned and show as dark teal lines about twice as wide as outside.
- **Crackle.** `POV_FIELD_STEPS` (5) steps a picture on the program's clock (35 steps a second, the virtual clock of blocking mode: one frame is one step),
  8 pictures in a loop (1.14 s), each bunk by its own offset from its WORLD position (`cell_hash`, so a bunk keeps it when the window moves;
  the bunks of a wall are not in step). The pictures (`tools/field_art.py`): a calm veil in two weights with a band that climbs once in
  the loop, seven hair-thin faint tracks across the opening, each with a bright stretch that travels along it (head: a spark), a thin
  glow at both sides and along the top. The weights of the whole picture are the same in every picture (nothing flashes); the last picture is
  followed by the first without a jump (`tests/test_field.py`, `Pictures`).
- **Theme lump `POVFIELD`** (optional, 584 bytes, `tools/make_theme.py` `povfield_lump`): `POVF`, version 1, the number of pictures n (1..8),
  2 reserved bytes; 256 bytes the weight per colour index (0: no texel of that index is drawn), 256 bytes the shine; 8 names of 8 bytes, the textures of the
  pictures (`POVFLD0`..`POVFLD7`, 256 x 70 texels, one picture lump each, `PQFLD0`.., **numbered one after the other**: the engine knows
  the field by that range). A wrong size, magic or version ends the start with a message; **a missing picture
  or no lump: no field, no error.** An older program ignores the lump (and the textures).
- **Without the lump, or without a marauder in a bunk, a picture is byte for byte that of the build before** (`tests/test_field.py`, `NoField`,
  reference build in `POV_OLD_BIN`).
- Measured (`python3 tools/measure_field.py`, 400 pictures, 4 runs, this machine, ms a picture without writing it, the 16 bunks of the south wall
  all in view, 16 cells away): 672 x 324: 4.19 without a field, 4.54 with 16 fields (+0.35); 1280 x 800: 18.06 and 19.32 (+1.3), about 7 percent.
  The drawer costs what a masked column costs (a table lookup a point); the work is the area of the fields in the picture. Between the build
  before the field and this one the same scene without any field measured about 1 ms (6 percent) slower at 1280 x 800 and 0.3 ms at 672 x 324, also with a theme
  without the lump (where no field code runs): a difference of the builds that this change does not explain (memory layout is the guess, not measured).
- Samples: `python3 tools/field_samples.py [--size 672x324] [--dim 32]` writes `out/muster-kraftfeld/kraftfeld-<A|B|C>-<view>-<size>.png`; views `frontal`,
  `frontal-weit` (the occupied bunk between empty ones), `schraeg`, `von-innen`, `phase-1` and `phase-2` (ten steps apart), and `frontal-nacht`, `schraeg-nacht` (midnight).
- Tests: `python3 -m unittest tests.test_field`.

## Rubble

A wall that a bomb has broken and a tower that is out of function are, for the server, ground one sees over and walks over
(`feste_objekte.py` counts only edges and towers in function as solid: one source for the bodies and the sight). So the
program draws them as **low floors**, not as obstacles. Capability `rubble`:

- **Kinds** `rubble` (row character `r`, a wall blown up) and `tower_down` (`u`, the stump of a tower out of function): a heap,
  not a slab (#969): a cell is `POV_H_RUBBLE + POV_RUBBLE_STEP * k` high, k = 0..2 chosen by its world position (`cell_hash`,
  `kind_height`), so **16, 24 or 32 units** and the edge of a breach is ragged; all under the eye (41). The base height
  `POV_H_RUBBLE` = **16 units** (`doomgeneric/pov_control.c`; `H_RUBBLE` in `tools/pov_measures.py`, a test holds both
  equal), under the engine's step of 24 (nothing stops a body, and the program never stops one: the server sends it), and far
  under the eye (41). The sight goes over it into the room behind (a thing behind a breach is seen, behind a whole wall it is
  not); the eye stands `POV_H_RUBBLE` higher on it like on any floor. Both kinds have the sky for a ceiling like the wall.
  The whole edge of a wall is one breach as the server reports it (`active: false` per edge): the bridge sends `r` for it.
- **Without a theme** they look like the wall and the tower (the IWAD's textures and flats), but low. **With a theme** the lump
  `POVRUB` (776 bytes, `tools/make_theme.py` `povrub_lump`: `POVU`, version 1, then for `rubble` and `tower_down` 16 slots of the
  texture of the east/west edge, of the north/south edge and the flat) names their faces: a heap of broken wall in two looks
  a and b (a slot per look, the cell's world position `cell_hash` chooses, so a cell keeps its look when the window moves) and a
  stump of the tower. A theme without the lump shows them like wall and tower. Without the characters `r`, `u` and the kinds a
  picture is byte for byte that of the build before (`tests/test_rubble.py`, `Unchanged`, reference build in `POV_OLD_BIN`).
- **Surface templates** `assets/surfaces/{rubble_a,rubble_b,tower_down}-{top,side}.png` and the four of the hole's edge
  `assets/surfaces/{hole_rim_a,hole_rim_b,hole_rim_c,hole_break}-side.png` ("The pit, the break and the rim"): own work of the project, made in the
  graphics workshop as 3D models (like the figures, "Own figures"): the heaps from the workshop's `schutt_a`/`schutt_b`, the stump
  from a new `turm_stumpf`, rendered from above over one cell (256 x 256 points, 2 to the unit) and from the front (2 to the
  unit, ground at the bottom). 8 bit paletted PNG of palette INDICES of the theme layout like the figures' (value v + 1 is the
  index v). In the heap's and the stump's templates there is no transparency: where nothing is rendered the ground shows. A top is
  256 x 256, a side holds the lowest `2 * H_RUBBLE` rows only (a wall of 16 units shows nothing above; its first row is the top edge,
  as the lower texture hangs from the higher floor). The faces `x` of a side are made from its faces `y` (the x tones of the role). The
  heap takes the role `wall`, the stump the role `tower`; the navy line of the render becomes the line index of the surface it lies on.
  The intact wall's render (`mauer-*`) is not used: the intact wall has its drawn faces ("Surfaces with life"). The hole's templates
  differ: the three **rim** templates (`lochrand_a/b/c-side`, 256 x 32 points, the lowest rows of the render) are masked pictures, so
  a point with nothing rendered is TRANSPARENT in the template (value 0 of the PNG, no palette entry, as in a figure's template), not
  ground; the **break** template (`bruchkante-side`, 256 x 64 points = 32 units from the top of the render's outline) has the thin
  crust on top in the shaded ground and the stone in the faces `y` of the role `wall`, and a block that was broken out of the stone
  (nothing rendered) is the darkest tone `y1` of the face, a shadow in the stone, not ground.
- **Make anew.** `python3 tools/make_surfaces.py <picture-dir>` (folders `schutt_a-top`, `schutt_a-side`, `schutt_b-top`,
  `schutt_b-side`, `turm_stumpf-top`, `turm_stumpf-side` and for the hole's edge `lochrand_a-side`, `lochrand_b-side`,
  `lochrand_c-side`, `bruchkante-side`, each with `idle_dir0.png`; a template whose folder is missing stays as it is); standard
  library only, deterministic (`POV_SURFACE_RENDERS=<picture-dir>` lets `tests/test_theme.py` compare). A theme is built from the
  templates alone.

**The heap's own ground (#969).** The surfaces are mostly bare ground between the broken pieces (the top of `rubble_a` is 91 %
the ground's index): drawn as they are, a breach vanished from a few cells on, a thin line at the foot of the far wall. The
theme gives the gaps the heap's own ground: on the top the shade of the ground, on the side the darker face of the role. The
side texture repeats the template's rows down to the highest heap (`H_RUBBLE_MOST` in `tools/pov_measures.py`), the rest is
ground. `tests/test_door.py` (`Heaps`) holds the heights against the source and the picture of a breach ten cells away.

## Doors

Every standing wall has a door in its middle that only the bodies of the field's owner pass (cos20 concept §14.11.15 M3).
Drawn as open ground it looked like a breach: a monster stood in front of it and seemed to wait at an open way (cos20 #969).
Capability `door`:

- **Kind** `door` (row character `D`): the floor of the empty cell (height 0, the ground's flats), and on each edge towards
  open ground (an empty cell or a hole) a **gate of bars**: the masked middle texture of both sidedefs of that line, from the
  floor to the top of the wall (`rowoffset` = `POV_H_WALL - POV_CEIL_SKY`: the middle texture hangs from the lower ceiling,
  the sky). Edges to a wall, a cell or another door carry none; the gate goes when the door goes (`gate_set`).
- **It is drawn, it stops nothing.** The sight goes through the bars (a thing behind the gate is seen); a body walks through
  it as the server sends it (the owner's bodies pass, nothing else comes there).
- **Texture.** A theme carries `POVGATE` (`tools/make_theme.py` `gate_patch`): 256 x 64 texels with real gaps (posts only
  for the bars and the rails), in the tower's tones. The masked path of the engine draws one texel to the unit upright
  and two along the edge (it knows no tall columns), so it is 64 rows high for a wall of 64 units. Without a theme the
  IWAD's `MIDBARS3`; a set of textures with neither draws no gate.
- **Kind** `door_open` (row character `d`, capability `gate`, cos20 #969 T5): a door while a body of the field's owner
  touches it (the bridge knows the owner from the level's zone and each body's player). Its gate **sinks into the floor**
  in `POV_GATE_MS` (0.5 s): `rowoffset` grows by the units sunk, and the engine draws nothing of a masked texture under
  the floor of the opening; fully down the middle texture is taken off. Is the cell `door` again, the gate rises the same
  way. In the snap and with `-pov-rise 0` it is there at once (`gate_aim`, `gate_update`).
- **Tests** `tests/test_door.py`: door, open ground, wall and rubble give four pictures; a marauder behind the gate is seen;
  no gate towards walls; the gate goes with the door; the theme's gate has the wall's height. `Gate`: sunk it is the
  picture of open ground, on its way neither, shut again the whole gate; seen first as open, or without animation, at once.

## Deployables

Capability `deployable`: the thing kinds `bomb`, `mega_bomb` and `mine` ("Thing kinds") for a program that has it; the
bridge sends the line it sends for any thing (`thing <id> bomb <x> <y> 0`). Each is small, lies on the floor and looks the
same from every side (one look, rotation 0). **Drawn twice their size:** true to scale they are 0.4 m (13 x 13, 18 x 17, 18 x 8 points) and not recognisable at a few cells; at twice the size (26 x 26, 37 x 34, 36 x 15) they are about as large as the loot (24 x 19). `DEPLOYABLE_SCALE = 2` in `tools/make_figures.py`: these three kinds are reduced from the 160 points to the metre of the renders by 2.5 instead of 5 (blocks of 2 and 3 render points alternating, the origin on a block edge), the same role table. The figures are the project's own, from the workshop's `hazard_model.py`
(`bomb`, `mega_bomb`, `mine`), reduced like the others (`tools/make_figures.py`, folders `hz-<kind>`, one picture
`idle_dir0.png`): templates `assets/figures/{bomb,mega_bomb,mine}-0.png`, the body in the tower's tones, the warhead and the
tips in the wall's. Sprites `BAR1A0`, `FCANA0`, `SMITA0` (free names, not used by the other kinds; without a theme they are
the IWAD's barrel, burning barrel and stalagmite).

## Own figures

The eight thing kinds (`marauder`, `monster`, `bird`, `corpse`, `loot`, `bomb`, `mega_bomb`, `mine`) have figures of their own. A theme carries them as the
sprites of its range (`S_START`..`S_END` replace the IWAD's), so `python3 tools/make_theme.py <theme>` builds everything and
needs neither Blender nor any picture outside this repository. Without a theme the IWAD's placeholders are drawn as before.

- **Origin.** Own work of the project: 3D models written as scripts for Blender (the project's graphics workshop, not part of
  this repository), rendered orthographic from eye height (the corpse and the loot from 15 degrees above), 160 render points to
  the metre, 8 directions. `tools/make_figures.py <picture-dir>` reduces the renders by 5 to **32 points to the metre**
  (one point = one unit of the engine; a wall's 128 units are a cell of 4 m), puts every point on a role of the theme layout
  and writes the templates. The renders are not part of the repository, the templates are.
- **Templates.** `assets/figures/<kind>-<direction>.png`: 29 small files (largest 9.6 kB, 103.0 kB together, with the twelve looks of the monster; before them 2.9 kB and 46.0 kB, with the four looks of the dying of the marauder; before those 2.0 kB and 37.5 kB; with the three deployables 0.94 kB of it; before the strips of the fight 1.6 kB and 24.0 kB), 8 bit paletted
  PNG cut to the figure's box. A template holds the palette INDICES of the theme layout (`theme_art.py`), not colours, so it is
  the same file for every theme; the PNG's own palette only shows it in the colours of `wueste`. Value 0 is transparent, value
  v + 1 is the index v. The private chunk `cORg` holds the origin (left and top offset of the Doom picture). Direction 0: the
  figure faces the viewer; 1 turns towards the viewer's right, and so on counter-clockwise seen from above. Engine rotation n
  (1..8) is direction -(n - 1) mod 8. A figure uses only the navy and the keys `t0`, `t1`, `y0`, `y1` of the roles (the x
  keys of a role are hazed earlier than a sprite's light is). **A kind with several looks** (the bird has five, the marauder fourteen, the monster twelve: `FRAMES` in
  `tools/figures.py`) is still one file a direction: the looks stand side by side in one strip, their origin rows on one line, and
  the private chunk `cFRM` holds for each look its first column, width, height, left and top offset (`figures.read_frames`,
  `write_strip`; `read_template` gives the first look). The strip of a direction keeps the name `bird-<direction>.png`; the first look of every strip is the figure's
  look from before the strips (a test compares them with the templates of that time).
- **Sprites.** `TROOA1`..`A8` (marauder), `BOSSA1`..`L8` (monster: A idle, B..E the four pictures of a walking cycle, F..H its attack, I..L its dying), `TROOA1`..`N8` (marauder: A idle, B..G the six pictures of a walking cycle, H fire, I hit, J fall, K..N the four pictures of its dying, standing to lying), `HEADA1`..`E8` (bird: A glide, B wings up,
  C wings down, D perched, E attack), `POL5A0` (corpse), `BPAKA0` (loot) and the three small sprites of a shot `PUFFA0`, `PUFFB0`
  (the muzzle flash, two pictures), `PUFFC0` (the point the trace takes its colour from), made in `tools/figures.py` (`fight_lumps`), no
  template file; 256 lumps, 1,004.6 kB with the deployables (168 and 341.5 kB before the monster's twelve looks, 136 and 286.5 kB before the marauder's dying) (`BAR1A0`, `FCANA0`, `SMITA0`). A theme PWAD grows from 8,286,919 to 8,425,336 bytes (+138,417; before the bird's looks:
  8,378,052) and now to 8,573,104 (+147,768 for the fight). The theme `wueste` grew from 9,080,512 to 9,135,941 bytes (+55,429) with the four looks of the dying (32 lumps) and to 9,800,457 bytes (+664,516) with the twelve looks of the monster (88 lumps). Two builds are the same bytes.
- **Sizes** (measured on the renders, outline included; origin at the feet): monster (the cluster on four legs of cos20 #941; before it 3.66 m, 117 x 82 points) 3.25 m high,
  3.8 m wide from the front (4.4 m at an angle at the widest, its legs splayed) and from the side 3.0 m in the idle look (96 points) and 3.7 m in the second look (117 points; the old monster was 3.66 m high), 104 x 121 points in the idle look, lying (look L) 47 points high; marauder 64 points (2.0 m); bird 3.04 m of wing span, 1.27 m high, 98 x 40 points
  (glide; wings up 58 points high, wings down 40, perched 42 high and 35 to 69 wide), its origin at its lowest point, so with the
  lift of 40 units (`s_thing_kind`) it floats from 40 to 81 units over the floor (to 98 with the wings up, plus the swing of 6);
  corpse 61 x 13 points; loot 24 x 19; bomb 26 x 26, mega_bomb 37 x 34, mine 36 x 15 (drawn at twice their true size, see "Deployables"; a theme PWAD is now 8,820,647 bytes with the faces of "Rubble").
- **Tones.** The monster is the dark one: its darkest prisms are the navy of the lines, its purple and olive prisms the tower's
  `y1` and `y0`; it has no face: its core glows in the tones of `wall` (calm; the render's two tones of it) and in the tone of `own` (yellow or
  orange: bright in every theme) when the mouth is open in the attack, so the core holds in all three themes. (Before cos20 #941: body navy, eyes and teeth in `own`.) A darker tone than the navy does not exist in the
  layout, and the marauder already uses `y1`, the darkest of the roles. The haze (measured with the monster at 6 to 80 m in
  `wueste`): the navy is not hazed at any distance, `y1` not up to 80 m, the tops `t*` and the `own` tone from about 24 m (one
  step to the horizon colour). A far monster is therefore a dark body with a hazed rim.
- **The deployables** (`bomb`, `mega_bomb`, `mine`) are three more templates of the same kind ("Deployables").
- **Make anew.** Render the models (picture folders `marauder`, `monster`, `bird`, `corpse`, `loot` with `idle_dir0..7.png`,
  `walk_0_dir0..7.png` .. `walk_5_dir0..7.png`, `fire_dir0..7.png`, `hit_dir0..7.png` and `fall_dir0..7.png` for the marauder,
  `idle`, `walk1..4`, `attack1..3` and `die1..4` (`<name>_dir0..7.png`) for the monster, `glide_dir0..7.png`, `flap_a_dir0..7.png`, `flap_b_dir0..7.png`, `sit_dir0..7.png` and `attack_dir0..7.png` for the bird, `idle_dir0.png` for the corpse and
  the loot), then
  `python3 tools/make_figures.py <picture-dir>` and commit the templates. The colour tables of the render colours are at the
  top of `tools/make_figures.py`.
- **Licence.** The figure pictures (the models, the renders and the templates in `assets/figures/`) are own work of the
  project and under the licence of this repository, GPL-2.0-or-later, like the pictures `tools/theme_art.py` draws.
  No third-party picture is used.
- **Not done.** The iso view (`frontend/landing/iso`, `monster.png`) still has the old monster: it is not rendered from this model (its sheet has other rows). The marauder's `fall` look is in the strip and not shown yet
  (it needs the height from the stream).
- **Source art, found with the walking cycle and mended.** The first renders of `walk_0..5` had only three different pictures
  (`walk_0` = `walk_3` = idle, `walk_1` = `walk_2`, `walk_4` = `walk_5`): the gait put the legs at `sin` of the phase, which
  is the same at 60 and 120 degrees. The model now puts them at `cos` of the phase and lifts only the foot that swings forward
  (cos20 `scripts/sprite-pipeline/marauder_model.py`, `_gait_pose`); all six pictures differ. Idle, fire, hit and fall are
  byte-equal to before.
- **Cost.** 20 figures in view, 672 x 324, 400 pictures, 3 runs: 4.98 ms before (theme with the IWAD's sprites) and 4.19 ms after
  per picture; 0.94 ms without a theme.
- Tests: `python3 -m unittest tests.test_figures tests.test_flight`.

### Flying and perching

A bird that flies beats its wings and swings up and down; a bird that stands sits on the floor. The program decides this alone,
from what it gets (`thing <id> bird <x> <y> <angle>`) and from its clock; the bridge sends nothing new, there is no new
capability word.

- **Flying or standing.** A thing is *moving* in the step a `thing` line changes its x or y. A bird whose position did not change for
  `POV_FLY_HOLD_STEPS` = 28 steps (0.8 s) is *standing*. The bridge steps 5 to 8 times a second ("The window"), a moving thing
  changes in every line, so 0.8 s are four lines of the slowest writer: a short gap in the lines does not make a bird land, a bird
  that hovers on one spot does not hover for long. A line that only turns it (same x and y), or repeats the position, does not
  count as moving. The clock is the engine step of "Rise and sink": 35 a second live, one step a drawn picture in blocking mode.
- **Landing and take-off.** The air under the bird goes from 0 (on the floor) to `POV_AIR_STEPS` = 28 (flight) at one step a step,
  up while it moves and down while it stands, and its height is eased with the smoothstep of a cell's travel: landing and take-off
  take 0.8 s, they glide, a bird that stops and moves again turns round half way. The floor is the one of the sector under the
  bird (`commit()`), so a bird over a wall or a tower perches on its top, and one over a cell that rises or sinks goes with it.
- **In the air.** Height over the floor: the lift of the table (40 units) plus a swing of 6 units (19 cm) with a period of
  `POV_BOB_STEPS` = 49 steps (1.4 s). The wings beat with `POV_BEAT_STEPS` = 10 steps, 3.5 beats a second, in the order glide, wings up,
  glide, wings down: looks `A A B B B A A C C C` of the steps of one beat. The swing is sampled where the look changes, so a
  flier needs a new picture only at those steps (measured live: 10 pictures in the first 0.5 s of a bird's flight, none for a perched bird).
  Every bird has its own offset (its id) in beat and swing, a flock does not beat in step. A bird first seen counts as
  moving (it came into the window flying); standing birds start flying after a `thing` line with a new position only.
- **Perched.** Look D, the wings folded, the feet and the loot on the floor of its sector (the lowest point of the sprite is its origin
  like in flight, so it is on the floor, not 40 units over it). It keeps the direction of its last line. A perched bird costs nothing
  live: no picture is drawn for it.
- **Without a theme** the placeholder sprite has one look: the bird still swings by 6 units and sinks to the floor when it stands;
  nothing else changes. A theme made before the looks existed (a sprite with the frame A only) is drawn the same way. Only
  `HEAD` with at least four frames in a theme switches the looks on.
- **Determinism.** The look and the height are a function of the clock, of the ids and of the lines (position at the clock of the
  line); the same lines and the same number of pictures give the same pictures, byte for byte (`tests/test_flight.py`).
- **Table.** `s_thing_kind` has a motion per kind (`MOTION_NONE`, `MOTION_FLIER`). The state of a thing is `pov_thing_t` (last
  position, clock of the last move, air, ids); `thing_look` gives the frame and the height for a clock, `thing_air` the air.
- **Samples and cost.** `python3 tools/bird_samples.py` writes `out/samples-bird/` (`flight`: wings up, half spread, wings down from the
  front, side and rear; `perched`: on the floor and on a wall; `landing`: ten pictures from flight to perching) for the themes and
  without. Cost, `python3 tools/measure_flight.py [--old-bin ...]` (20 birds, 672 x 324, 400 pictures, 3 runs, `work_ms`): see the
  table below. The program takes the clock and the table lookups only; nothing is allocated.

| Scene (20 birds) | Before | Now |
|---|---|---|
| standing (they perch after 1.6 s) | 4.47 | 4.41 |
| flying (every bird moves in every picture) | 4.35 | 4.36 |
| no bird | 4.25 | 4.07 |

- **Walking later (done for the marauder, "Walking and fighting"; the rest is the monster's).** The marauder and the monster could walk with the same means: more looks in the strip of the kind (a step
  left, a step right, `FRAMES` in `tools/figures.py` and the strip writer need no change), a `MOTION_WALKER` in the table whose look
  is chosen from the distance moved (the state has the last position; a step per unit of path, not per second, so a walker that
  moves slowly steps slowly) and which stands in the idle look (A) after the same hold, and a height of 0. What is missing is the
  art: two or three poses of each in eight directions, rendered like the bird's (`render_sheet.py` poses), and the colour tables
  of `tools/make_figures.py` which already cover the figure. What a new line from the bridge could do better: a `thing` line has
  the position of the moment, so a bird that glides slowly and a bird that is waiting for the next report look alike; a flag
  or the speed in the line would end the 0.8 s guess (and let a hovering bird, if there ever is one, hover).

## Walking and fighting

A marauder that moves walks; a marauder or a bird that fires shows it; a trace and a muzzle flash show where a shot went. The word is
`fight` (capability, "Capabilities"); the lines are `shot` and `hit`. All of it needs a theme with the new strips ("Own figures"): without a theme,
or with a theme made before them, the lines are accepted and nothing of the fight is seen (the pictures are the old ones). A program built
with `make -f Makefile.headless NO_FIGHT=1` (`-DPOV_NO_FIGHT`, binary `cosmergon-pov-headless-nofight`, `capabilities-nofight` without the
word) has none of it: no walking, no pose, `shot` and `hit` are unknown lines (rejected, counted); its pictures are those of the build before,
byte for byte (`tests/test_fight.py`, `Without`). **That is the hard rule: without the word, the old pictures.**

| Line | Meaning | Limits |
|---|---|---|
| `shot <id> <angle>` | the thing `id` fires along `angle` (degrees, 0 = east, counter-clockwise, as for `thing`) | id 0..255 of a thing that was placed and not removed (else the line is rejected); angle within +-1,000,000 |
| `hit <id>` | the thing `id` is hit | id as above |

A line with a missing or extra field, an id that is no integer 0..255 or names no thing, an angle that is no number or outside the limit, or a
word in capitals is rejected as a whole, counted, and changes nothing (as every line, "Lines").

- **Walking** needs no line. A marauder is *moving* in the step a `thing` line changes its x or y, and *standing* when its position did not
  change for `POV_WALK_HOLD_STEPS` = 14 steps (0.4 s: two lines of the slowest writer, 5 a second; a bird takes 28 because it hovers). A
  moving marauder shows the six pictures of the walking cycle (looks B..G of the strip), each held `POV_WALK_BEAT_STEPS` = 5 steps (143 ms),
  so one cycle is 30 steps (0.86 s); a standing one the idle look (A). A marauder seen first stands. The beat of a marauder starts at an
  offset of 3 steps times its id, so a group does not step in unison. **Why 5 steps:** the clock is the steps of "Rise and sink" (35 a
  second), the program does not know a speed (a `thing` line is a position), so the cadence is that of a stride, not of a distance: a
  figure of 2 m walks at about 1.6 m/s with 0.7 m between the feet, a cycle (two steps) is 1.4 m in 0.86 s, a picture 143 ms.
  A walker that is faster or slower than that skates a little or hardly moves its feet; a distance-based stride would need a speed from the
  stream, which the lines do not carry (the same reason the bird's flight is guessed from the position, "Flying and perching").
- **The monster** (cos20 #941; a theme with its strip of twelve, else it is drawn as before, one look): it walks like a marauder (it is a `MOTION_WALKER`), the four looks B..E each
  `POV_MONSTER_BEAT_STEPS` = 8 steps (229 ms, the cycle 0.91 s: it is large and slow), standing after the same 14 steps; `shot` shows its attack F, G, H, one third of the 300 ms each; `hit` changes
  nothing; it has no fall look. The dying: "Dying and rising". The pictures are chosen in `thing_look` (the monster's branch), the layout of looks in `die_base`, `die_has`
  and the enums `MONSTER_LOOKS`.. at the head of the file. A monster that is defeated is sent as `corpse` under its key (`scope.py`, `sight`); a `gone` is a thing that left the stream
  (also out of the window) and is not read as a defeat: it is removed at once. Tests: `tests/test_fight.py`, `Monster`; the figures `tests/test_figures.py`, `MonsterLooks`.
- **Fire.** `shot` on a marauder: the look H (fire) for `POV_FIRE_STEPS` = 11 steps (300 ms; 10.5 rounded) from the next picture, over
  walking and standing. On a bird: the fifth look, E (attack), for the same time, with the wing beat of the air kept: the bird still moves
  in height. No flash, no trace. On a monster (a theme with its twelve looks): the looks F, G, H one third of the 300 ms each (wind up, thrust, back), no flash, the trace of a marauder's shot; with one look: no pose. On loot and corpse: nothing.
- **Hit.** `hit` on a marauder: the look I for `POV_HIT_STEPS` = 9 steps (250 ms; 8.75 rounded). The last of `shot` and `hit` decides the
  pose, each running its own time from its line. Bird and monster: nothing new (the monster has no hit look). The look J (fall) is in the strip and not used yet.
- **Muzzle flash.** A marauder's shot only: two pictures of 2 x 2 units (6 cm), the bright and the dim tone of the role `own` (the
  theme's palette: bright in every theme), each 2 steps (4 steps, 114 ms), at the muzzle: 20 units in front of the marauder's origin along the
  angle, 40 units over its floor (the eye is 41). A sprite of the theme (`PUFFA0`, `PUFFB0`).
- **Trace.** Of every shot of a marauder and a monster (muzzle for the monster: 30 units ahead, 60 over the floor): a line five points wide of
  the picture (`POV_TRACE_WIDTH`), the tone of `PUFFC0` (`own`, bright), seen for `POV_TRACE_STEPS` = 4 steps (120 ms rounded down: 114 ms). It runs along the
  angle at the height of the muzzle up to `POV_TRACE_RANGE` = 384 units (12 m) or up to the last point, tested every 2 units, whose floor is not higher than
  the muzzle: a wall (64 units), a cell (128) and a tower (147) stop it, the empty ground and a hole do not. The muzzle and the end are taken when
  the line comes; a marauder that moves afterwards does not move them.
  **How it is drawn, and why:** Doom has no depth buffer; a sprite is clipped against the walls by the column of the nearest wall segment in
  front of it. The trace is cut into pieces of at most 32 units (`POV_TRACE_PIECE`, 12 pieces make the range) and each piece is a vissprite like a
  thing (`R_ProjectTrace`): sorted by its depth with the other sprites, clipped by `R_DrawSprite` against the walls and by the sprites in front
  of it. It is not drawn as a sprite but as the straight line between its two projected ends (a straight line of the world is a straight line on the
  picture), one point in every column, or the run of points in a column where the line is steeper than 45 degrees, widened across its
  direction (two points on each side of the one in a column: above and below for a flat line, left and right in the run of a steep one), so it is five
  points wide at every distance. Every point of the widening is set with the clipping of the point it comes from, so a wall or sprite in front hides it
  and the edge of the picture cuts it (the columns of the piece are widened by two for the clipping). Small point sprites in a row would be as
  thick as the point is near and dotted where it is far. The line is the engine's point, not the file's: at the default size (320 x 200 shown
  twice, 640 x 400) it is ten pixels wide in the file, with `size` five.
- **No outline round them.** The outline pass puts a line on the point of lower rank where two classes meet, so a bright point in a dark
  surround would get a dark rim as thick as itself. The flash and the trace are therefore an *overlay*: drawn into a buffer (`pov_over`,
  `r_draw.c`) with the same clipping, covered by every sprite that is drawn after them, and put on the picture after the outline pass
  (`overlay_apply`). The overlay belongs to the viewer's own level, not to the levels seen through a hole.
- **Limits.** At most `POV_MAX_SHOTS` = 8 shots are seen at a time; a ninth takes the place of the oldest (they last 114 ms: a writer
  would have to send more than 70 shots a second). `MAXVISSPRITES` is 256 + 8 x 13 (`r_things.h`; "Renderer limits"). The overlay has room for
  `POV_OVER_MAX` = 65536 points (the trace is at most the width of the picture, 1280 at the most, five points wide: 8 shots 51,200); beyond that a point is not set.
- **Live mode.** A shot makes a picture due when it starts and each time its flash picture, its trace or a pose changes or ends (a
  signature of the shots is compared with that of the last picture, as for the bird's looks); a marauder that stands and does not shoot
  costs no picture.
- **Clock.** Blocking mode counts a picture as one step and the first picture after the line is the first step of the pose (age 0), live
  mode counts the clock; the same lines and the same number of pictures give the same pictures, byte for byte.
- **Samples and cost.** `python3 tools/measure_fight.py [--old-bin ...]` (20 marauders, three shots a picture at the most, 400 pictures, 3 runs, `work_ms`):
  | ms a picture, 20 marauders | 672 x 324 before | 672 x 324 now | 1280 x 800 before | 1280 x 800 now |
|---|---|---|---|---|
| standing | 4.54 | 4.54 | 17.55 | 17.46 |
| walking (every one moves in every picture) | 4.26 | 4.65 | 17.00 | 16.87 |
| fighting (walking, three shots a picture) | | 4.62 | | 18.03 |
| shots (standing, three shots a picture) | | 4.66 | | 18.88 |

  The machine is noisy (the runs of one cell differ by up to 0.9 ms at 672 x 324); the shots cost about 1 ms a picture at 1280 x 800
  (5 percent: eight traces across the picture, the flashes and the copy of the overlay), nothing that shows at 672 x 324. The
  program takes the clock and table lookups for the looks; the overlay is a list of the points set, cleared with it.
- **Tests.** `python3 -m unittest tests.test_fight`: without the word the old pictures (the build without it against the old build; a
  theme without the strips; no theme), the walking cycle (the six looks in order, 5 steps each, 30 for the cycle, 14 steps to stand,
  one phase a marauder, no walking for the others), `shot` (the look is the strip's fire look, the flash two pictures of at most two units,
  the trace five points wide across its direction (flat, steep, slanted) without a gap to the edge of the picture and gone after 120 ms, a wall stops it, a wall or a sprite in front hides it,
  the angle, the bird's attack, the monster's trace with its one look, loot and corpse nothing), `hit` (the look, 250 ms, the last line decides), the wrong lines (rejected,
  counted, nothing changes), 400 random shots, and live mode (pictures while a shot is seen, none after). Which look is shown is proved
  with themes whose strips are written in another order, not with the program's own table. `tests/test_control.py` has the lines in its
  bad lines and in the 20,000 random valid ones, `tests/test_kinds.py` the probe of the word.

### Dying and rising

`thing <id> corpse ...` for an id that was a `marauder` or a `monster` (the bridge's way of laying it down: a downed body keeps its key) plays the four looks K..N of the marauder's strip (the monster's I..L), 120 ms
(4 steps) each, with its own sprite in the direction it faced when it fell (the corpse line's angle does not turn it); then the
corpse (`POL5`) stands. `thing <id> marauder ...` for an id that was a corpse plays the same four backwards (N..K) and then the marauder
stands. A change of mind in the middle goes on from the picture it shows, without a jump. A corpse or a marauder seen first, the
bird, loot, a theme with the strip of ten and a program built with `NO_FIGHT=1` show nothing new. No new line, no new capability word (it is part of `fight`).
In live mode the pictures come from the clock (`things_changed`); once the corpse lies it costs nothing. Code: `die_look`, `thing_place`,
`commit` in `doomgeneric/pov_control.c`. The four looks were added to the strips of A..J without touching those (rendered `die_1..4` of the
Blender model; a full new render set differed by 0..33 points a look and would have changed the pictures of the old looks, which `Without` holds byte for byte).
Tests: `tests/test_fight.py`, `Dying` (the four in order, the angle, rising, repeated lines, a change in the middle, the others, a theme of ten) and `Live`.
Measured (`tools/measure_fight.py`, no dying in its scenes, noisy machine): 672 x 324 5.7 to 6.4 ms, 1280 x 800 19.4 to 21.2 ms a picture with 20 marauders.

## Falling

A thing and the camera can stand above or sink below the floor of their cell. The word is `fall` (capability); the lines are `cam <x> <y> <angle> <z>`
and `thing <id> <kind> <x> <y> <angle> <z>`, z an integer in units (32 to the metre, a storey 128), the height of the **feet** over the floor of
the shown level: `cam` -128..128, `thing` -2048..128. Without z the feet stand on the floor as before. A program built with
`make -f Makefile.headless NO_FALL=1` (`-DPOV_NO_FALL`, binary `cosmergon-pov-headless-nofall`, `capabilities-nofall`) takes no z: such a line
is rejected as a whole and counted. Lines without z give pictures byte for byte those of the build before (`tests/test_fall.py`, `Without`;
reference `out/old/pov-before-fall`).

- **The camera**: the eye stands 41 units over the feet, so z = 0 is the eye of a camera without z. The program keeps the eye at least one unit
  over the floor (the bridge changes the shown level before the eye gets under it; this is a guard outside the contract).
- **A ride** (cos20 #1257): while the camera stands in a shaft and its height is not 0, the floor of both cells of the shaft lies at its feet
  in every picture: the body stands on it and rides with it, and the eye may go under the floor of the level (the sill of the opening passes).
  Leaving the shaft or height 0 puts the floor back to what the `shaft` line said. Things in the shaft ride along. The picture is the one of
  the `shaft` line with the same height and a camera without z, byte for byte (`tests/test_ring.py`, `Ride`); the bridge uses the camera's
  height because the floor of the `shaft` line glides by itself, 1.2 s a storey and anew at every line, and would stay behind the body.
- **Gliding**: a new z is reached linearly 14 steps (0.4 s) after the line, from the height shown at that moment (a continuous fall stays steady, and
  the picture is never more than 0.4 s behind the last line; the floor of a shaft glides 1.2 s, smoothstep, "The field's rim"). A thing seen for the first time
  stands at its z. When a `world` line names another field (the shown level changed) the next `cam` sets the height at once.
- **The fall look**: a marauder whose z in a line is lower than in its last line shows the strip's tenth picture (`fall`) until 14 steps after that
  line (the rule "stands" of walking, and it beats fire, hit and walking). Monster, bird, loot and corpse only sink. Needs a theme with the strip of ten (the dying: of fourteen, see "Dying and rising").
- **Under the floor**: a thing whose feet are under the floor of a **hole** is seen through the hole: its parts above the line where the floor stands at its
  depth are drawn as always, the parts under it only on the points of the hole (`pov_sub_column`, r_things.c), so the rim hides what lies under the floor around
  the hole, and what is drawn clears the hole's points for the levels below (it stands in front of them). Under the floor of any other cell the thing is
  not drawn. A `below k thing` has no z: it stands on the floor of its level.
- **Not done**: a thing deeper than the next level's floor is not cut by that floor (the bridge changes a falling thing to `below` when it lands); the
  sunk thing is ordered by distance with the other sprites, so a sprite farther away that stands on the rim's far side is drawn first and may have cleared
  hole points the nearer sunk thing would have used (not seen with one thing in a hole).
- **Measured** (1280 x 800, theme `wueste`, 20 marauders, ms a picture, 400 pictures, mean of 3 runs): the same scene (the camera swings, every marauder moves a hair) without z lines 4.17 ms at 672 x 324 and 16.82 ms at 1280 x 800 (the build before: 4.18 and 16.85); the camera and all 20 marauders sinking in every picture (z lines, no hole) 4.23 and 16.91 (0.4 percent); 20 marauders sunk in an 7 x 7 hole 4.06 and 16.35 (the hole's fill is cheaper than the floor it replaces). A falling camera costs nothing the engine does not do for any camera; a sunk thing costs the mask test of its columns. Taken with a one-off script on the lines of `tools/measure_fight.py` (no new tool).
- **Tests**: `python3 -m unittest tests.test_fall`: z = 0 is no z, the wall seen from a lower and a higher eye, the glide (14 steps, monotone, from the height shown),
  the field change, the fall look and its 14 steps (proved with a theme whose strip starts with the fall look), a thing that does not sink does not fall, the
  glide of a thing, a thing in a hole seen and one deep under it hidden by the rim, one on the hole as before, the levels below behind it, a thing under a floor that is no
  hole hidden, the rejected lines, the program without the word, the byte-equal pictures without z.

## HUD

Texts on the finished picture, set by the bridge (capability words `hud` and `hudtext`). They are laid on the true-colour picture
**after the palette** (`POV_ControlHudOverlay`, called by `I_FinishUpdate` in `i_video.c` just before `DG_DrawFrame`; headless writes
it into the PPM, the window gives it to SDL), so they look the same in every theme. Drawn in output points (`pov_out_scale` included).

| Line | Meaning |
|---|---|
| `hud where <text>` | top right, permanent |
| `hud do <text>` | the mission line, bottom right, permanent while set |
| `hud say <text>` | replaces the mission line for 6 s (210 steps, `POV_HUD_SAY_STEPS`), then the mission line is back (or nothing); a new `say` replaces the old one and restarts the time |
| `hud on <text>` | accepted (old bridges send it), **not drawn** |
| `hud rows <n>` | rows of the terminal field, 4..200 (else rejected); line height in points = picture height / n (whole number). Default 12 |
| `hud colours <rrggbb> <rrggbb>` | font colour, panel colour (six hex digits each, else rejected). Default `c0c8f4`, `1b1b27` |

- `<text>` is the **rest of the line** after the word (it has spaces), UTF-8. Accepted: printable ASCII 0x20-0x7E and valid UTF-8
  multi-byte characters; a control character, 0x7F, a tab or invalid UTF-8 (overlong, surrogate, above U+10FFFF, C1 controls) rejects
  the whole line (counted, no crash). Drawn: ASCII 0x20-0x7E, U+00B7 (middle dot) and U+2014 (em dash); any other character is a gap of
  one character width. At most **40 characters** (not bytes) are shown. No change of case. An empty text clears the element. A line is
  at most 255 bytes like every line.
- **Look.** A panel per text, one line high, flush in its corner (no gap to the edge), its width the text width plus 2 x padding,
  padding = round(0.3 x line height). Every point of the panel is the picture mixed with the panel colour at
  `POV_HUD_PANEL_PERCENT` (80; the contrast of the default font colour over the panel on a white ground is at least 4.5, WCAG, tested). The font is mixed over the darkened point by the glyph's coverage (smooth edges). No shadow, no outline. A text wider than the
  picture is right-aligned and cut at the left edge.
- **Font.** JetBrains Mono Regular 2.304 (the dashboard's font), copyright the JetBrains Mono Project Authors, **SIL Open Font
  License 1.1** (`LICENSE-JetBrainsMono.txt`, copied into the program archive). The program reads **no font file and has no font
  library**: `doomgeneric/pov_hud_font.h` holds coverage tables (0..255, run-length coded) of 97 glyphs in the sizes 12, 14, 16, 18, 20,
  24 and 28 px, fixed cells (the advance wide, ascent + descent high: 12 x 27 at 20 px). At run time the largest table whose cell is not
  higher than the line height is used (a line lower than the smallest cell: the smallest table, the panel as high as its cell); the
  glyph sits vertically centred in the panel. The font tables are under the SIL OFL 1.1 and are compiled into the GPL-2.0 program; the licence text is shipped with every archive (bundling "with any software", OFL 1.1 no. 2).
- **Making the tables again** (only for a new font version or size): `bash scripts/download-jetbrainsmono.sh` (pinned URL and SHA-256;
  `assets/fonts/` is not checked in), then `python3 tools/make_hud_font.py --version 2.304` (needs PIL, which the program does not).
  The header is checked in.
- **Key `H`** in the window program hides all elements and shows them again (`doomgeneric_pov.c`, `POV_ControlToggleHud`). The
  headless program gets no keys; there the key does nothing, so nothing tests it.
- `make -f Makefile.headless NO_HUD=1` builds a program without the HUD (`-DPOV_NO_HUD`): `hud` lines are unknown lines, the
  capabilities file has neither `hud` nor `hudtext`, key H does nothing.
- Tests: `python3 -m unittest tests.test_hud` (not covered: key H, see above).

## The sky (package P7)

A theme with the lumps `POVSKY`, `POVWLD`, `POVCLS`, `POVSTR` draws its own sky, point by point in the size of the
picture (`pov_sky.c`, called from `R_DrawPlanes`, in place of the texture column). Without them (no theme, or an older
theme) the sky is the IWAD's or the theme's texture as before; without a theme nothing changes (the hashes of
`81fb3a0`, `a38a6b4` and `7b88364` are a test).

### Why not a bigger texture, and why not an angle layer
The first sky was a 1024 x 128 texture (the sun an ellipse: 119 x 83 points at 672 x 324, 226 x 166 at 1280 x 640 at
`a38a6b4`). The second one painted clouds into a layer of (azimuth, tan elevation) and projected it flat: the flat
base of a cloud leaned towards the edge of the picture and all clouds looked equally far ("they tip to the middle").
Now every cloud is a body at a place in the world and the picture is a perspective of that world.
A point of the picture looks along `(u, v, 1)` with `u, v` in units of `f = width / 2`; azimuth is
`viewangle + xtoviewangle[x]`, `tan(elevation) = v / sqrt(1 + u^2)`. Rows and columns step alike: a disc is round at every
shape, and nothing depends on a texture's resolution.

### The world the field lies in
A cell is a cube of 4 m (128 units, 32 units a metre). A field is one plane of a cube; a cube has N x N x N cells (the
main world N = 128: 512 m a side, 128 fields). The cubes of a room stand at whole grid positions `(cube_x, cube_y, cube_z)`
with a gap: one grid step is 2.5 cube widths (1.5 widths of air; 1280 m for N = 128). All cubes share ONE sky.

New control lines (all checked like every line; without a theme with a sky they change nothing):

| Line | Meaning | Limits |
|---|---|---|
| `world <cube_x> <cube_y> <cube_z> <level> <dim>` | where the field lies: the grid position of its cube, the level of the field in the cube, the cube's dimension in cells. Default `0 0 0 0 128` | positions integers within +-10,000; dim 8..1024; level 0..dim-1 |
| `cube <id> <cube_x> <cube_y> <cube_z> <dim>` | a neighbour cube at its grid position (places or moves it) | id 0..63, as above |
| `nocube <id>` | removes a neighbour cube (unknown id: nothing happens) | id 0..63 |
| `clouds <seconds>` | the WORLD TIME of the clouds (they move with the wind in the world) | 0..10,000,000 |
| `daytime <minutes>` | time of day, see below | 0..1439 |

The camera's place in the world is `world` + `origin` + `cam`: `x = cube_x * step + (origin_x + cam_x) * 128`, same for y,
`z = cube_z * step + level * 128 + eye height` (step = 2.5 * dim * 128 units; `origin` is the field coordinate of the
window's cell 0, 0 in cells; the eye is `viewz`). Two programs with the same world time at other places see the same sky
from their places (a test: cube (1,0,0) with `origin 0` is cube (0,0,0) with `origin 320`, 320 cells = one step: the sky
above the border wall is identical, point for point). `cube` lines are one line each, so a change is atomic; a bridge
sends the neighbours it knows once (up to 64) and `nocube` for those that go. The bridge sends `world` once and again when
the field's level changes, `clouds` once at the start (the world time; live mode adds the engine clock).

### Clouds (lumps `POVWLD`, `POVCLS`)
Upright bodies turned to the viewer at world positions `(x, y, height of the base)` on a periodic tile of 16 km (the nearest
image is taken, so the sky is the same everywhere); 110 clouds in four layers of base height 450, 650, 900 and 1250 m (+-50) above
the lowest cube, 65 percent of them clustered (sigma 1.8 km) over the middle where the cubes stand, the rest all round; width
250..650 m times 1.0 to 1.9 by layer, no two of a layer overlapping. The perspective is the planar one: size in points
`f * width / depth` (depth = distance along the view), centre `cx + f * lateral / depth`, base row
`cy - f * (height - eye height) / depth`. The lower edge is a row of the picture at every place and angle. A cloud is a
picture (sprite) of 1024 x 320 texels with three smaller copies (512, 256, 128 wide, every second column and row), picked
so that a texel is not smaller than a point; 8 shapes (5 with 6 to 9 bumps for the big ones, 3 with 3 or 4 for those under
330 m wide: calm silhouettes for the small, far ones), flat fill, one shade tone on the lower right edge. A cloud nearer than its width
would be wider than 1500 points (a texel of 1.5 points: no steps at 1280) is not drawn. The wind is the same for every
cloud, 4 m/s to the east, in the WORLD: near clouds cross the picture faster than far ones (the parallax is the geometry).
The outline is drawn by the outline pass (1 point, 2 from 901 wide); clouds and cubes are rank 0 (the line is on their
own side, in the haze colour of their distance, see below), the sky rank 1.
Depth: every sky point has a depth (a float row per column): a cloud and a cube are drawn in any order and the nearer
wins, so clouds pass in front of a cube and disappear behind it; the sun, moon and stars are behind everything.
Limit (not smoothed): a cloud closer than the width limit pops in and out. From the low levels this is out of the picture (the
lowest layer is 400 m or more over the eye, over 40 degrees at 400 m); for an eye as high as the cloud layers (levels above
about 100 look at the lowest layer from the side) a passing cloud can pop at the sides of the picture.

### Neighbour cubes
A box at its place (corner at `cube * step`, edge `dim * 128` units), drawn per column: the horizontal ray against the
footprint gives the face it enters through (x: tone 1, y: tone 2) and its distance, the vertical extent follows from the
heights `(z - eye) / distance`. Only what is above the horizon is drawn (the floor of the field is below it), so the top
face is never seen, the underside is (a cube above the eye). Level lines: a power of two of horizontal lines on the face,
as many as stay 12 points apart (a face at 1000 m on a 512 m cube: 16 levels at 1280 wide, 8 at 672; none when they would be closer than that),
drawn as the darker tone of the same face (no extra outline). Perspective: a 512 m cube whose face is 1020 m away is 28
degrees wide and (from level 0) reaches the top of the picture (26.6 degrees), a test compares edges and top with the corners (within 3 points at
320, 672 and 1280 wide). The border wall of the window (512 units, 24 cells from the middle: about 8.7 degrees) hides the lower
part; the higher the level, the less is left: from level 60 (240 m) a neighbour rises 14.9 degrees, so about 6 degrees over the wall;
from level 115 (460 m) nothing shows over the wall. The samples show levels 5, 60 and 115.

### Haze ("Luftperspektive", not fog)
Style limit (less glow and fog, more surface): no soft volumes, no gradient, no blur. Flat
steps towards the colour of the horizon, lines get lighter, near things stay as they are. The theme has one value, `fog`:
0 off, 1 light (the default), 2 clear (the samples `dunst-*` show all three).
- **The field** (ground, walls, tops, bands, the border wall): three steps by distance through the COLORMAP rows
  `row_s - 1`, `row_s` and `row_s + 1` (`row_s` the start row of the surface's orientation): from 640, 1280 and 3000 units
  (the strokes are folded before 640 units, so no stroke has a haze colour). Share towards the horizon colour: 0.12, 0.26, 0.42
  times `fog` (at most 0.95). The rows beyond `row_s` are new: upstream's light tables end at 2048 units, so for a
  theme `MAXLIGHTZ` is 256 and a flat beyond `POVFOG` distance (3000) and a wall whose normalised scale is below 160 * 65536 / 3000
  take the next row (`pov_fog_j`, `R_FogRow`, `r_main.c`, `r_segs.c`); the entries that existed keep their level (80 / (j + 1)
  is 0 from j = 80 on), so without a theme the pictures are byte for byte the old ones. A surface and its fleck stage share one
  hazed index (a face's second tone is gone far away, like the ground tints), 16 groups x 3 steps = 48 palette indices
  (`theme_art.FOG_GROUPS`). The border wall (one texture for four sides, so no orientation) is always at the last step, the
  far horizon.
- **Lines** (`POVFOG`: per colour index the index of a line drawn on it): a line on a hazed point is a hazed navy (six
  steps, 0.15 .. 0.85), so lines get lighter, not thicker. The lines of clouds and cubes follow the haze of their distance.
- **Clouds and cubes** by their distance in metres: clouds at 1800, 3200, 5000 (shares 0, 0.3, 0.5, 0.7), cubes at 1000, 2000,
  3500 (0.45, 0.6, 0.72, 0.85: the nearest cube is already 1020 m away): they stand pale in the haze.
- The haze colour is the sky's horizon colour of the time of day (it is part of each key palette).
- **Contrast, derived** (`tests.test_world.Haze`): the roles of a step are the roles mixed with the same horizon colour by the
  same share, so the difference of two is `(1 - share)` times the difference at step 0; the bound at each of the 11 key
  palettes and each step is the day's weakest pair times the section's light factor times `(1 - share)`, less sqrt(3); for
  `fog` 1 and 2 in all three themes.
Palette budget: 172..251 of 256 (48 field, 6 clouds, 6 hazed navies, 20 cubes).

### The sky's own layers (back to front)
Bands (16 flat colours of 3 degrees), stars (240, fixed to the world, 1 to 2 points, only at night), the sun (06:00 to 19:00) or the
moon (19:00 to 06:00, a crescent); then cubes and clouds with depth. Sun and moon: a disc of angular radius 4.5 / 3.6 degrees
at `(cx - f tan(d), cy - f tan(el) / cos(d))`, radius `f tan(r)` points, round at every shape (320 x 200, 672 x 324, 1280 x 640,
1280 x 800 are a test); (without a `clock`; with one the discs stand where the astronomy puts them, "The sky and the shadows follow the clock") the arc is simple, not astronomy: elevation `21 sin(pi p)` (higher is never in the picture: no pitch,
a half angle of 25.7 degrees at 672 x 324), azimuth east at the rise through south to west at the set. The border wall hides
everything under 8.7 degrees: the sun is over it from about 07:45 to 17:15, the moon from about 20:30 to 04:30.

### Clouds drift without load
Wind 4 m/s: a cloud 1000 m away crosses 0.23 degrees a second, the nearest ones about three times that. The cloud time is
the world time: blocking mode (headless, tests) the last `clouds` line (default 0), so a picture depends only on the input; live
mode adds the engine clock. Live mode redraws when ANY visible cloud has moved a whole point on the picture since the last
picture (`POV_SkyDirty`: one projection per cloud and tick, 110 a tick), so the nearest cloud sets the rate (the next layer
sets it when the nearest has left). Measured (headless live, 10 s, default place, four directions): **0.4 to 0.8 pictures a
second at 320 x 200, 0.7 to 1.1 at 672 x 324, 1.9 to 3.3 at 1280 x 800** (computed from the clouds and the geometry in
`tests.test_sky.Live`).

### The time of day (the bridge's part)
(With the line `clock` the palette follows the sun's height instead of this minute: "The sky and the shadows follow the clock".)

The program has no clock and no time zone knowledge. The sender (the SDK's bridge) sends **`daytime <minutes>`** with
the local time it chose (default Europe/Berlin, the user may choose another zone), minutes since midnight 0..1439.
**Once a minute is enough** (and once at the start); the palette is mixed for that minute. Optionally `clouds
<seconds>` at the start. Without the line the time is 720 (noon, the day palette). A line that is not an integer in
range is rejected like any bad line.

Way: **one palette per key of the day in `PLAYPAL`** (Doom's own mechanism, `I_SetPalette`) **and an integer mix of the
two keys around the minute** in the engine (`POV_SkyPalette`, `tools/theme_day.palette_at` is the same arithmetic;
a test compares the two against the picture). Keys (minutes): 0, 270 night; 360 dawn; 450 morning; 600 and 960 day;
1080 evening; 1130 sunset; 1200 dusk; 1275 and 1440 night: 11 palettes, 8.4 kB. Why this and not one palette per
minute: 1440 palettes would be 1.1 MB a theme for the same result; and not 14 fixed palettes: a step of 14 sections
shows. How many steps: the largest change of one colour channel between two minutes is 3 of 255 levels (dusk, the
fastest) in each of the three themes, 1 to 2 in most of the day (`tests.test_sky`, bound 4); the sender's rate (a
minute) is the limit, a faster sender would need no more palettes (the mix has 256 steps per segment).
Whether 3 levels a minute are visible to the eye is not tested (only looked at: not noticeable in a sheet).

The light of a section (`tools/theme_day.py`): the world's colours are multiplied (night 0.68 / 0.78 / 1.0 with a
bluish haze of 14 percent, dusk violet, sunset and dawn warm, morning and evening slightly warm, day 1), the sky
bands, the sun, the clouds and the moon change colour. The roles (ground, border, cell, own, wall, tower) keep
their character: a multiply keeps ratios, hues stay apart. The night is blue and bright, not dark: the mean Lab
lightness of the six roles is 58 of 77 at noon (wueste), the stars and the moon are light on a mid blue.

**Contrast, derived not set** (`tests.test_sky.Palette`, every minute, three themes): the difference of two
colours (RGB) is multiplied per channel by `(1 - haze) * mul`, so its length falls to at most the smallest such
factor times the day's; the bound is the DAY state's weakest pair of the six roles times the weaker factor of the
two keys around the minute, less sqrt(3) for the rounding to whole values. Measured RGB distance of the weakest
pair: day 51.0 (wueste), 37.9 (gelbestadt), 33.9 (blaustadt); lowest over the day 40.1, 28.8, 22.9. Lab (dE76)
of the weakest pair on the hour: 12.9 to 16.7 (A), 9.2 to 11.9 (B), 4.8 to 7.4 (C: ground and tower are pale
blue-grey at night, 4.8; the theme C was weak in the day too, 7.2).

### The sky and the shadows follow the clock

cos20 #1039. Until now the sky knew neither the place nor the date: a fixed arc `21 sin(pi p)` between 06:00 and 19:00 and a palette by the
hour. With the line `clock` the sky is the real one, and everything else is derived from it: the discs, the light of the day, the eruption's
sun and the shadows. Without `clock` nothing changes, byte for byte (`tests.test_astro.Lines`: eight pictures of the program before, in three
themes and without one, the build with `NO_SHADOWS=1` the same).

**Axes.** The world's axes of "Lines" hold here as everywhere: **0 degrees is east, angles run counter-clockwise, north is 90, west 180, south 270.**
NOAA's azimuth runs from the north, clockwise; `pov_astro.c` returns `az = 90 - az_NOAA` (mod 360). So the sun at noon in Hamburg stands at 270,
at noon in Sydney at about 90. A shadow runs along `az + 180`.

**The place.** `place <lat> <lon>`; Hamburg (53.5511 N, 9.9937 E) until a line says another. The program has no clock and no time zone: the sender
sends `clock` (once at the start, then once a minute is enough) and the place. The clock does not run by itself, not in live mode either.
`daytime` still works without a `clock`; with one it is ignored (there is no line to go back).

**The sun** (`POV_AstroSun`): the algorithm of the NOAA Global Monitoring Laboratory's solar calculator ("Solar Calculation Details"), which is
Jean Meeus, *Astronomical Algorithms*, 2nd ed., chapter 25 (low accuracy): geometric mean longitude and anomaly, equation of the centre, apparent
longitude, obliquity, declination, equation of time, true solar time, hour angle, `sin el = sin(lat) sin(dec) + cos(lat) cos(dec) cos(H)`. No
refraction (0.5 degrees at the horizon, under 0.05 above 8.7 degrees, where only a shadow is cast). Measured: against Meeus example 25.a (13
October 1992: right ascension 198.38083, declination -7.78507, distance 0.99766) within 0.0005 degrees; against the NOAA spreadsheet written
out a second time in Python (`tests/test_astro.py`; the arc cosine for the azimuth where the C code uses the arc tangent) in 240 times at five places
(Hamburg, Sydney, 0/0, Reykjavik, Tierra del Fuego) within 1e-9 degrees (it is the same algorithm twice; the check is that the C code does what the
algorithm says, the published example that the algorithm is right), plausibility in Hamburg: 21 June 13:25 CEST **59.9 degrees**, 21 December 12:10
CET **13.0 degrees**, solar noon at azimuth 270. The contract is 0.5 degrees.

**The moon** (`POV_AstroMoon`): Meeus chapter 47, the periodic terms of longitude (31), latitude (28) and distance cut to the terms over about 0.01
degree, plus the three additive terms, the eccentricity factor `E`, the main term of the nutation; then chapter 13 (equatorial coordinates), chapter 12
(sidereal time) and **chapter 40 (the parallax): the observer is not at the centre of the earth**, which moves the moon by up to 0.95 degrees; the phase
from chapter 48: elongation, phase angle `i`, lit share `(1 + cos i) / 2`. UT is taken for the dynamical time (about a minute: 0.01 degrees).
Measured: against Meeus example 47.a (12 April 1992 0h TD: longitude 133.167265, latitude -3.229126, distance 368409.7 km) 133.167504, -3.227094,
368428.3 km (0.0002 and 0.002 degrees, 19 km); azimuth and elevation against the moon's vector minus the observer's on the WGS84 ellipsoid,
rotated into the horizon (a second derivation of the parallax, 120 times at three places) within 0.0002 degrees; the phase at the new moon of 18
February 1977 (Meeus 49.a) under 0.2 percent lit, at the lunar eclipse of 15 June 1973 over 99.5 percent, at the first quarter of December 2026
about a half. The contract is 1 degree.

**The key of the day by the sun's height.** The 11 key palettes and their integer mix are as they were (`POV_SkyPalette`, `tools/theme_day.palette_at`:
unchanged, held against each other by `tests.test_sky`). Only the way to a minute is new: the height of the sun (and whether it is before or after its
noon) chooses a virtual minute, and `POV_SkyPalette` mixes that. Table (`pov_sky.c: POV_SkySunMinute`, `tools/theme_day.minute_of_sun`; linear between
the rows, rounded half up, under the first row and over the last the key stands):

| Sun | Before its noon | After its noon |
|---|---|---|
| -12 degrees | minute 270, night | 1275, night |
| -6 | | 1200, dusk |
| 0 | 360, dawn | 1130, sunset |
| 10 | 450, morning | 1080, evening |
| 25 | 600, day | 960, day |

So the palette follows the sun, not the hour: the summer noon (60 degrees) is the day, the winter noon (13 degrees) a mix of morning and day;
a day that never gets high stays warm. The stars show when the key says so (as before, `stars` of the key).

**The discs.** The sun (angular radius 4.5 degrees, as before) and the moon (3.6) stand at their azimuth and elevation, at
`(cx - f tan(d), cy - f tan(el) / cos(d))` with `d` the azimuth against the view. Both can be in the sky at the same time. Higher than the picture
reaches (no pitch: 25.7 degrees at 672 x 324) they are not seen; the border wall (8.7 degrees) covers what is under it, as before. The moon is drawn as
its phase: a point of the disc with the normal `(u, v, sqrt(1 - u^2 - v^2))` is lit when `s sin(i) + sqrt(1 - u^2 - v^2) cos(i) > 0`, `s` the part
of `(u, v)` along the direction to the sun on the picture; that direction is the position angle at the moon in the horizon's frame (right =
`-sin(dAz) cos(el_sun)`, up = `cos(el_moon) sin(el_sun) - sin(el_moon) cos(el_sun) cos(dAz)`). A new moon is not drawn, a crescent is a crescent
with its bright side towards the sun. Measured (`tests.test_astro.Bodies`): the sun's centre within 2 points of the projection of the NOAA place at
672 x 324, the lit share of the moon within 8 percent of the computed one in four phases, the direction of the bright side within 12 degrees.

**The eruption's sun** (`flare`, "Effects") is THE sun with a clock: its disc stands at the real azimuth and elevation (before: 50 and 17 degrees);
under the horizon there is none, only the tint.

**Not done, as it is:** refraction; ΔT; the sun's and the moon's size (the discs are 17 times the real width, as before); a clock that runs by itself;
a way back to `daytime`.

### Samples
    python3 tools/shadow_samples.py [--out DIR]   # out/muster-schatten/: Hamburg on 21 June and 21 December, the full moon, the top views ("Shadows")
    python3 tools/theme_samples.py --sky      # out/muster-himmel/: A and B, 672x324 and 1280x640 (tools/sky_samples.py)

`tageslauf-<A|B>-<size>.png` (06:00 08:00 12:00 16:00 18:30 20:00 23:00 03:00, the view towards the sun or moon, eight
neighbour cubes, labelled), `rundblick-...` (four directions at 16:00, none of the cubes to the south), `wolkenzug-...`
(five pictures 10 s apart from a world time at which a cloud nearer than the east cube crosses it), `gang-...` (the camera
goes 5 steps across the field, 40 m apart), `dunst-...` (`fog` 0, 1, 2), `ebenen-...` (levels 5, 60, 115), and every picture of
the day alone (`einzel-...-<hhmm>.png`). The scene is a sparse field around the eye (24.5, 24.5), the window at cells 40..88 of
the field (the middle of its cube), the cube at (0, 0, 0). `theme_samples.berlin_minutes()` gives the Berlin minutes.

### Measured (`tools/measure_size.py` and a sky-heavy scene: an empty field with a wall, the camera turning)
ms a picture, 400 pictures, 3 runs, before (`7b88364`) / after (the machine is noisy: +-0.2 ms between runs):

| Size | Scene | Before | After |
|---|---|---|---|
| 672 x 324 | wueste, the usual scene | 4.37 | 4.63 |
| 1280 x 800 | wueste, the usual scene | 16.49 | 17.94 |
| 672 x 324 | sky-heavy | 3.84 | 4.17 (with 8 cubes 4.59) |
| 1280 x 800 | sky-heavy | 15.48 | 17.08 (with 8 cubes 18.66) |

Without a theme nothing changed (0.54 / 1.11 / 4.38). The clouds cost about +6 to +10 percent a picture, 8 neighbour cubes
about +10 percent more. Memory at 1280 x 800: 34.1 MB resident against 32.4 MB; the sprite lump is 3.5 MB (a theme file 8.0 MB against 6.6),
the zone has 17.95 MB free of 24 (19.34 before).

### Tests
    python3 -m unittest tests.test_sky tests.test_world
`test_sky`: the time of day (lines, palettes, contrast), the sun round, live drift, outline. `test_world`: the lines, clouds
against the perspective (size, place, lower edge a row in 3 shapes x 2 directions x 3 places, size by distance, parallax by a
step and by the wind), one sky for all cubes, cubes against their corners, depth order, the haze in flat steps, the haze contrast.

## Shadows

cos20 #1039, package P3. With a `clock` the sun and the moon throw shadows: of the walls, the blocks, the towers and the bunks' rim, and of every
thing (a marauder, a monster, a bird, the small ones too). Shadows are drawn by `pov_shadow.c`; the line `shadows 0|1` turns them off and on (default
on), the build `make -f Makefile.headless NO_SHADOWS=1` (own directory, binary `cosmergon-pov-headless-noshadows`, `capabilities-noshadows` without
the word `shadows`) has no shadow code at all: `tests.test_shadow.Switch` holds that it draws, with a clock, what the full build draws after
`shadows 0`, and, without a clock, the pictures of the program before. A program without a `clock` has no shadow (no light).

**Geometry.** The light comes from the sun if it stands at least 8.7 degrees over the horizon, else from the moon if it does, and its lit share
is over 5 percent, else there is none (the border wall of the window is 512 units high at 3072 and hides what is lower: `POV_SH_WALL_EL`, the
eye is 41). A body of height `h` throws a shadow of length `h / tan(el)` away from the light (azimuth + 180): the shadow of a prism is the convex
hull of its footprint and the footprint moved by that vector `v` (Minkowski sum of the square and the segment); the same construction as the iso
view's (`schatten.js`, #501). The map is built as its dual: **a map of the window from above, 8 texels to a cell edge (16 units)**, and a texel is dark
when, going from its centre towards the light in steps of 8 units, the height of what stands over the cell beneath the ray is above `floor + d tan(el)`
at distance `d`. That is the same set (a prism has vertical faces, so the ray is blocked exactly where the hull lies), it handles every body in one
pass (a wall, a block, a tower, the tops of lower blocks as bodies of their own height over their floor), and it needs no list of polygons. The cells
come from the sectors every picture (`sectors[].floorheight`; a bunk (ceiling under the sky) or a shaft portal stands as high as the rim, 128, and its floor is
always dark: a roof is over it). The map is built again when a cell has changed or the light has moved by more than 0.25 degrees (`LIGHT_MOVE`);
`stderr` ends with `shadow: maps=<n>` (how many times, only when it was built). A block that rises changes in every picture of its rise: the map is built
in each of them. **The map is 8 to a cell, not 4 (the plan: a quarter cell):** a texel of a quarter cell is 32 units, a metre; at three cells' distance
a step in the shadow's edge is 28 points wide at 672 (and the edge of a diagonal shadow is all steps); 16 units halves it. The price is the build, 16 ms
(measured, 672 x 324 scene below), once for a sun that moves by a quarter of a degree (a minute) and not at all for a camera or a thing that moves.

**Things** (`POV_ShadowThing`, every picture, into a copy of the map): a cylinder is the hull of two discs, the foot disc moved by `z_bottom / tan(el)` and
the head disc by `z_top / tan(el)` (a capsule), so the shadow starts at the feet and a body in the air (a bird 40 units up, a marauder at `thing ... z`) throws
it displaced. Radius and height per kind (`s_thing_body`, from "Own figures", "Sizes"): marauder 24 x 64, loot 10 x 19, monster 46 x 104, bird 38 x 41 (over
its lift), corpse 28 x 13, bomb 14 x 26, mega_bomb 19 x 34, mine 20 x 15. The radius is the half width of the figure's silhouette on the ground, not the
body's (19 and 29 for marauder and monster): at the grazing view of the eye (41 units up) a capsule of the body's radius was a blade four points thick. A thing's shadow falls on the floor it stands on (the texels of cells with that
floor height), not on the next one.

**The floor** takes its darker tone where the map is dark: in `R_MapPlane` a floor in view (`pov_shadow_plane`: the plane under the eye, not a hole, not
in a level below: those have no shadows) is drawn in runs of lit and dark texels by `POV_ShadowSpan` (the position of a pixel is a world place: the flat's
`xfrac` and `-yfrac`), each run with the colormap table or its shadow table. The shadow table is the theme's (lump `POVSHD`, `tools/make_theme.py:
povshd_lump`): every table of the COLORMAP with the ground's colours (the ground, its two tints, and the three steps of haze) replaced by four
**indices of the ground in shadow**. **The palette of the themes has no free index** (the bunk's field has 36..39, 155 and 252..255): the four are twins
that no picture draws, the three of the pale ground tint (it has no lines) and the core twin of the cell's top (`theme_art.I_SHADOW`, held by
`tests.test_shadow.Palette`: no flat, no texture uses them); they are excluded where a twin is a line (the navy in the palette, `POVINK`) and are one
surface with the ground in the outline pass (no line between lit and dark ground). Colour: the ground times 0.60 in every channel (the same hue, darker: a
first try with a cool tint (0.55, 0.60, 0.80) turned sand into grey; `tests.test_shadow.Palette` holds hue and lightness in all 11 keys and three themes), and hazed at each step
like the ground (`theme_day` makes it for every key, so a shadow in the dusk is a dusk shadow). Without a theme (or a theme without `POVSHD`): the table six
rows darker of Doom's light tables. **Moon:** the engine mixes the four colours back towards the lit ground by 0.6 times the moon's lit share
(`shadow_palette` in `pov_control.c`; the key palettes hold the sun's shadow): a full moon throws 60 percent of the sun's, a half moon 30, none at a new moon.

**Walls.** A face (a seg) that looks away from the light takes the darker tone of its colour, one that looks at it the lighter one. Every role has the two
tones already (the x faces `x0`, `x1` and the y faces `y0`, `y1`, the y the darker); until now they were bound to the axis, now to the light: `POV_ShadowSegSetup`
takes the seg's normal `(dy, -dx)` against the light's direction; over 0.05 it looks at the light (a y face takes the x tone), under -0.05 away (an x face
takes the y tone), else it stays. Two more tables of `POVSHD` (the colours of the faces and their haze steps; the shadow lump has 784 bytes). No new colour is needed
(and no more is free). Not done: shadows on the faces (a tower's on a wall).

**Not done, as it is:** the levels below a hole have no shadow; the tops of blocks and of towers do not take a darker tone (the map knows a lower block's top is
shadowed, but only the ground has a shadow colour); sprites are not shaded; a thing's shadow does not climb a wall; a wall's shade is by the seg and not by the pixel.

### Measured (`python3 tools/measure_shadows.py`, the scene of `tools/measure_size.py` and four creatures, theme `wueste`, 400 pictures, 5 runs, ms a picture without writing it)

| Size | A no clock | B clock, `shadows 0` | C clock, shadows | D the moon | E sun moves every picture |
|---|---|---|---|---|---|
| 672 x 324 | 4.63 | 4.63 | 4.95 (**+7.0 percent against B**) | 4.97 (+7.4) | 20.54 (the map is built every time, 15.9 ms) |
| 1280 x 800 | 18.16 | 18.11 | 19.62 (+8.4) | 19.48 (+7.6) | 33.96 |

The bound of the plan, +15 percent at 672 x 324, holds with 8 points to spare; the new sky itself costs nothing (B against A). A program without a theme has no
shadow tone beyond the rows and costs the same per pixel.

### Samples and tests
    python3 tools/shadow_samples.py [--out DIR]    # Hamburg 21.06. and 21.12. 08:00, 12:00, 17:00 (the winter day also 11:00, 13:30), the full moon of 1 April 23:00, the top views
    python3 -m unittest tests.test_astro tests.test_shadow

`tools/shadow_samples.py` writes the pictures and **the top views** that measure direction and length: the shadow pixels of a tower, taken back to places on the ground
(the camera's height and the focal length give the distance of a row), over the hull the sun's azimuth and elevation say. `tests.test_astro`: the sun and the moon
against NOAA, Meeus and a derivation by vectors, the lines (18 of them, 16 bad), the pictures of the program before (hashes), the key of the day by the height of the sun
(table and picture), the discs where the astronomy puts them, the moon's phase and its bright side. `tests.test_shadow`: the line, the capability, the build
without shadows, direction and length of the shadow of a tower, a block and a wall at three times (every shadow pixel inside the hull, 95 percent of the floor of the hull in view
dark, none beyond it), a marauder's feet, a thing in the air, the monster's size, every kind of thing, no shadow under 8.7 degrees and none at the new moon, the moon's weaker
tone, the rule for the map's build, the faces' tones, the palette.

## Rise and sink (package P8)

**Rule: the height of a cell never changes in a jump, unless the window is set anew.** A `cell` or `row` line that changes the
kind of a cell so that its height changes makes the floor travel from the height it has NOW to the new one. Option
`-pov-rise <ms>` (whole milliseconds 0..10000, default 1200 = the cell animation of the iso client; 0 = jump as before;
anything else stops the program with a message, like `-pov-size`). No new control line. The upper limit is ten times the default:
a travel longer than that would hardly ever rest between two ticks of a world.

- **Clock:** engine steps, 35 a second: `ms * 35 / 1000` rounded, at least 1 (1200 ms = 42 steps). Blocking mode (headless):
  every drawn frame is one step, so the result depends only on the lines. Live mode (window, `POV_CONTROL_LIVE=1`): the wall
  clock (`I_GetTimeMS`) turned into steps, so `POV_FPS` does not change the length; a picture is due in every step in which
  something travels, and not otherwise.
- **Length:** the speed is the same for every kind, `POV_H_CELL` (128) units in the travel time: a cell takes 42 steps,
  a wall (64) 21, a tower (147) 49, a wall to cell (64 units) 21, a tower to cell (19 units) 7. A reversal takes the time of the way
  that is left (rounded up, at least one step): a cell that dies after 10 of its 42 steps sinks the 18.3 units it has risen in
  7 steps (the smoothstep is slow at its start). Why not one length for all: a wall would crawl at half the speed of a cell, and
  the way back from a reversal would need a second rule. The price: a tower needs 7 steps (0.2 s) more than a cell.
- **Curve:** smoothstep `3t^2 - 2t^3` in whole numbers: `from + (to - from) * k^2 (3n - 2k) / n^3` in 64 bit, rounded towards
  zero (n steps, k <= n), exact at both ends, monotone, never outside `[from, to]`. At most 1.5 times the mean speed.
- **Look while travelling:** a rising cell wears the wall texture and top of its NEW kind from the first step (`set_look`).
  A cell that sinks to `empty` keeps the look of its old kind until it is down, then it looks empty. A wall or a tower
  that comes down (to `rubble`, `tower_down`) keeps its look too and wears its rubble once it is down: with the heap's texture on its full
  height it looked hollow. Between two other raised kinds of a
  different height (wall to cell, tower to cell) the new kind's look applies at once and the height travels (the simplest readable form:
  the look is that of what it becomes, the height is what moves). Kinds of one height (`cell` and `own`) change at once, no travel.
  The lower texture of a step is pegged to the higher floor (no `ML_DONTPEGBOTTOM` on any line): its top row lies on the
  top edge of the cell, so a rising cell carries its texture along and does not slide it like a curtain (looked at in
  `out/muster-fahrt`, no change needed). A line that gives a cell the kind it already has changes nothing: the bridge may send all rows in every picture.
- **When nothing travels (the snap):** the window is "set anew" at the start and at every `origin` line. `origin` lets all
  travelling cells land at once (the world under them changed), re-assigns the looks and opens the snap: until every one of the 2304 cells
  has been written once since then, `cell` and `row` lines set heights at once. The snap also ends at a drawn frame in blocking mode (a `next`
  closes a picture); live mode ends it 18 steps (about 0.5 s) after the first line of the filling, at the start of the next tick, so that
  a picture whose lines arrive in two reads does not grow. The first filling is the same snap (open from the start; blocking mode: until the
  first frame). A bridge that sends `origin`, then 48 rows, then `next`, never sees a travel; a change in the following picture
  travels. **Without `origin`** (an older bridge) nothing tells a moved window from a world that ticked: everything whose kind changed travels
  (a window moved by one cell grows its changed cells for 1.2 s); a running travel is never broken by it (the same kind again changes nothing).
  No heuristic on purpose: a Life tick can change many cells too.
- **Things:** `commit()` sets `mo.z` from the floor of the thing's sector in every drawn frame, so they ride on a travelling floor.
  The camera too (`viewz` = floor + 41, every frame). A camera that stands in a rising cell (the server never does it, nothing pushes
  it out) rides up with its eye: no crash, no hall of mirrors, the neighbouring cells are seen from the new height
  (`out/muster-fahrt/kamera-in-fahrender-zelle.png`).
- **Passes:** outline, strokes, variants (by world position), haze and sky run on the finished picture of every step and need nothing for it.
- **Cost:** `rise_update` runs over the list of the travelling cells only (`s_moving`, at most 2304 entries, no allocation); nothing is looked at when nothing travels.
- **Measure** (`POV_RISE_TRACE=1`, stderr): per frame and per raised cell `rise: frame=<f> cell=<c> h=<16.16 floor> kind=<target> look=<kind of the look>`; for the tests.
- **Window above the limits (also P8):** `POV_ControlFitSize` (the window platform's call; the `size` line and `-pov-size` stay strict):
  inside 160 x 100 .. 1280 x 800 the window's own size; above in one or both axes the largest picture of the window's shape (scale `min(1280 / w, 800 / h)`,
  rounded to the nearest point; 701 x 833 gives 673 x 800, 1920 x 1080 gives 1280 x 720), stretched by SDL; below the minimum, or a shape no picture inside the
  limits has (3000 x 150 would need 1280 x 64), nothing changes as before. The renderer has no divisibility rule (odd sizes are allowed). The headless build
  has the test hook `POV_WINDOW=<w>x<h>`. The window build itself is still not run here (no SDL2); it passes the same call.

### Samples

    python3 tools/rise_samples.py        # out/muster-fahrt: auftauchen, versinken, glider; wueste and gelbestadt; 672x324 and 1280x640

### Measured (`tools/measure_size.py`, unchanged scene; `tools/measure_rise.py`; ms a picture, 3 runs, noisy machine)

Unchanged scene of `tools/measure_size.py` (no cell travels), before / after this package (same machine, noisy: the slowest values jump between runs):

| Size | Theme | Before mean | After mean | Before slowest | After slowest |
|---|---|---|---|---|---|
| 320 x 200 | none | 0.59 | 0.56 | 1.91 | 1.39 |
| 320 x 200 | wueste | 2.28 | 2.09 | 11.39 | 3.61 |
| 672 x 324 | none | 1.22 | 1.17 | 2.57 | 2.33 |
| 672 x 324 | wueste | 4.67 | 4.90 | 8.53 | 7.82 |
| 1280 x 800 | none | 4.83 | 4.73 | 8.13 | 7.92 |
| 1280 x 800 | wueste | 19.62 | 20.35 | 121.48 | 83.25 |

Worst case, `tools/measure_rise.py`: a checkerboard on the whole window whose 2304 cells all flip every 42 pictures, so all of them travel in every picture
(420 pictures, 3 runs), against the same lines with `-pov-rise 0` and against a field at rest with the default rise:

| Size | Theme | At rest | All flip, jumps (`-pov-rise 0`) | All travel (default) |
|---|---|---|---|---|
| 672 x 324 | none | 1.84 | 2.05 | 2.13 |
| 672 x 324 | wueste | 5.50 | 5.55 | 5.76 |
| 1280 x 800 | none | 6.08 | 6.41 | 6.43 |
| 1280 x 800 | wueste | 24.68 | 24.19 | 24.53 |

Travelling costs at most 0.2 ms a picture against jumping (inside the noise); a resting field costs nothing extra (no loop over the 2304 sectors).
(The checkerboard itself costs more than the usual scene: many faces; the 1280 x 800 slowest of 110 to 119 ms is the machine, it also shows with jumps.)

### Tests

    python3 -m unittest tests.test_rise tests.test_size.WindowFit
    POV_OLD_BIN=<build before P8> python3 -m unittest tests.test_rise.WithoutARise   # bit identity of -pov-rise 0

Existing tests: only `tests.test_control.test_cell_changes_the_picture_and_empty_restores_it` runs with `-pov-rise 0` (it asserts the state a cell
is set to, not the way there; the sinking cell would still be on its way in the next frame). All others are unchanged: their first filling is a snap.

## Holes and the levels below

The world is a cube of stacked square fields. Every level has the grid of the viewer's (48 x 48 cells) and lies one storey, 128 units,
under the one above. A **hole** is a floor cell whose floor is `-pov-hole-edge` units (default 16) under the ground, or with `-pov-hole-edge 0` of no thickness at the height of the empty cell; through it the viewer sees the level below,
with its cells, walls and things, and through the holes of that level the one under it, and so on (a comet drills a shaft through many
levels). The view only displays: nothing walks through a hole. The hole is a pit of `-pov-hole-edge` units (default 16) under the ground, with a
broken face on its edges and a rim of lumps ("The pit, the break and the rim"); `-pov-hole-edge 0` gives the floor of no thickness it had before.

### Lines

`cell <x> <y> hole` and the row character `H` (capability `hole`). With the capability `below` the levels under the viewer's are sent one at a time,
k = 1 directly below, k up to 16:

    below <k> row <y> <48 characters>            the same characters as `row`, `H` included
    below <k> cell <x> <y> <kind>                the same kinds as `cell`
    below <k> thing <id> <kind> <x> <y> <angle>  the same kinds and ranges as `thing`
    below <k> gone <id>
    below <k> clear                              forget the level: all cells empty, no things, and the level is not known

Every invalid line (k outside 1..16 included) is rejected as a whole, counted, and changes nothing (the rules of "Control channel").

- **The limit 16** is a cost limit: every level seen is one more drawing of the picture (measured below, 0.5 to 5 ms), and a ray that goes
  through 16 holes is 2,048 units, 64 m, under the eye, which crosses the plane of the viewer's floor at less than 2 % of that
  distance from the eye; the ids of level k are the wall ids plus `k << 8` (outline), 16 << 8 stays under the bit that the outline pass uses
  (0x8000). A bridge that has more levels sends the 16 nearest.
- **The ids of the things of a level are their own space**: id 0..255 on every level, independent of the viewer's level and of each other
  (a `thing 3` and a `below 1 thing 3` are two things). The pool is 16 x 256 things of 16 bytes (the kind and the position).
- **Known and unknown**: a level that never got a line other than `clear` is *unknown*; so is one that was cleared. `below k clear` and "never sent" are
  the same. A level that got any other accepted line is *known*, and a known level with nothing but empty cells is bare ground
  (empty floor), not a hole. The passes go down level by level and stop at the first unknown level.
- **Kinds on a level below**: every kind of `cell` is accepted. `alcove`, `shaftlo` and `shafthi` look like `ring` there (a level below has no recess
  and no `shaft` line); `own` and the others look as on the viewer's level. The cells of a level below do not travel (no rise and sink: the picture is
  put together from the level as it stands), and a thing there does not beat its wings (it shows its first frame, at the height of its kind).

### What a hole looks like

A hole with nothing known below is **a dark flat**: the darkest colour of the palette (lowest luminance, lowest index among equals), one flat tone
without texture, so that it differs from empty floor at every distance and in every theme (a theme's COLORMAP does not dim with distance, so a
darker light level would not do). The same fill stands for the ceiling of every level below (the viewer's floor): no sky shows through a hole.
A hole whose level below is unknown, a hole over a hole whose level below is unknown, and the deepest hole of a stack are all this fill,
as far as the window's far wall does not show (every level has the outer wall of the window, 128 units lower, so a hole over bare floor shows the
far wall as the viewer's level does).

### The pit, the break and the rim

Option `-pov-hole-edge <depth>`: a whole number of units, 0..`POV_EDGE_MAX` = 96, **default `POV_EDGE_DEFAULT` = 16** (0.5 m); anything else stops
the program with a message (like `-pov-rise`). No control line, so no capability word and no change to the table "Capabilities". 0 is the hole as
it was: the floor at the height of the ground, no break face, no rim, every picture byte for byte that of the build before (commit `0f58f0d`).

- **The pit.** The floor of a `hole` cell lies `depth` units under the ground (`kind_height`; the level below is seen through the hole as before,
  the plane of the hole sits that much lower). On a level below (`below <k>`) a hole is a pit in the same way.
- **The broken face.** On every edge between a hole and open ground (an empty cell, a door) the step is a wall of its own: the lower texture
  `POVBRKX`/`POVBRKY` of the theme (`hole_break-side`, 32 units of a crust and two courses of stone with broken-out blocks as shadow; the default pit of 16 shows the crust and the upper course, a deeper one the lower course too and beyond 32 that course again: the texture is 128 units, the deepest pit 96), hung from the ground like the face of a heap. A
  theme without it, or no theme, shows the face of the rubble (the IWAD's wall). The face is on the level's own edges and on those of a level below. A
  hole next to a shaft, a ring cell, a wall, a cell, a tower or rubble keeps the texture of that neighbour (it is the higher cell whose face one sees from the hole), so a
  shaft's gold stays gold; a heap of rubble is at most 32 units high and the pit 16 deeper, so under the heap's 32 units of face the rest of the drop is the heap's own ground.
- **The rim.** On an edge between a hole and an *empty* cell (not a door: its gate is there) stands a low rim of lumps, the masked middle
  texture of both sidedefs like the gate of a door (`rim_set`, `POVRIMA`/`B`/`C`; `hole_rim_a/b/c-side`): one texel to the unit upright and two along
  the edge, as high as the lumps of the three looks reach (15 units in the theme) and with gaps. Which look an edge has is chosen by `cell_hash` of the world
  position of the hole cell and the side of it: a, b, c, or **none (one edge in three)**, so a row of pieces does not read as a fence and a single hole is not hidden. The
  texture starts at one of eight places along the edge (`textureoffset`, also by the hash). A theme without the three textures has no rim. The rim stops
  no body and no sight (it is as low as a heap's smallest, under the eye at 41); it is drawn, and it hides the hole's content where it has a piece: a
  figure under the hole is hidden behind a piece and seen in a gap. The rim is only on the viewer's level, not on the levels below.
- **Mid textures of two-sided lines clear the hole mask.** `R_RenderMaskedSegRange` -> `R_DrawMaskedColumn` -> `pov_column_run` clears the mask
  for every point it draws, as a sprite does (the earlier sentence that they do not was true while the map had none). So the rim and the bars of
  a gate hide the level below at their points, and not at the points where the texture has no post. Seen in the passes of the levels below the
  middle textures of the viewer's level are still on the same lines: they are drawn at their own height (0 to 15 or 0 to 64 units over the viewer's floor, the
  texture hangs from the ceiling, which every level has at the same height) and a ray that crosses that height does so before it reaches the plane of the
  hole, so it hits them in the first pass already, where they clear the mask. Checked against a build that takes the viewer's middle textures off for the passes of the levels
  below (18 scenes: holes of two levels, doors with gates next to a hole, figures, three eye heights and angles): 16 pictures are byte for byte the same, two differ by 8 points of the outline (rows 248 to 250);
  nothing is drawn wrongly, so nothing is done about them.
- **The id of a masked texture.** A wall plane has an id for the outline pass (`pov_wall_id`, set in `R_StoreWallRange`). A masked middle texture
  is drawn later, after other walls and sprites, and used to take whatever id was last set: a rim or a gate looked different when a sprite
  was in the picture. The drawseg now keeps its id (`drawseg_t.povid`) and `R_RenderMaskedSegRange` sets it. A picture without a masked texture is unchanged.
- **Bodies.** A body over a hole stands on the ground's height: `body_floor` is 0 over a hole with a pit, so the camera, a thing and the muzzle of a shot are not
  sunk by the depth (the z of the bridge is counted from the floor of the shown level; z < 0 is under the floor of the hole, `povfloor` is the pit's floor, the line
  under which a sunk body is cut).
- **A hole that comes or goes** (cells travel, `-pov-rise` > 0): the cell wears its new look, with the face and the rim, from the first step, and its floor travels the
  depth of the pit in the time of a rise (the speed of every kind: `POV_H_CELL` units in the travel time, so 16 units are 6 steps at the default). A hole that
  comes is seen as a pit from the first step, with the break face growing as the floor sinks; a hole that goes has the ground's look and no rim at once, its
  floor rises and fills the pit. In the snap and with `-pov-rise 0` all of it is there at once.
- **What the see-through loses.** The near lip of a pit hides the floor behind it from a standing eye (41 units). The floor of a pit of `depth` units is seen
  only farther than the lip's distance times (41 + depth) / 41 behind the lip's line of sight, so the deeper the pit the less of the level below shows. Measured
  (672 x 324, theme `wueste`, points that change when the level below is known, against the same hole with `-pov-hole-edge 0`): a single cell seen obliquely from 4 cells
  shows 660 points flat, **0 at 16** and 0 at 32 (at 16 the floor would show only from 712 units, the far wall is at 640: what is seen is the far wall's upper 10 of 16 units and the rim);
  a hole of 2 x 2 cells from 2.5 cells shows 4,709 flat, **1,514 at 16** (32 %) and 240 at 32. A higher eye (`cam <x> <y> <angle> <z>`) sees more, a larger or nearer hole more, and a pit of 8
  units nearly everything; the switch trades depth against the view through the hole.
- **Samples.** `python3 tools/hole_edge_samples.py [--out DIR] [--old-bin BIN]`: four scenes (A a 2 x 2 hole from 2.5 cells, B from 10 cells, C one hole
  seen obliquely from 4 cells beside a wall and a heap, D close to the edge), off (`0`) and default, 672 x 324 and 1280 x 800, theme `wueste`; with `--old-bin` the
  pictures of "off" are compared byte for byte with the build before.

### How it is drawn

Several passes over the same map (the same BSP, the same 48 x 48 sectors), masked:

1. The viewer's level is drawn as always, except that the floor plane of a `hole` cell has the picture number `numflats` (no flat lump): `R_MapPlane`
   fills its spans with the dark fill and sets the same points in a parallel mask (`pov_hole_mask`, one byte a point). A sprite
   that stands in front of a hole covers its points: `R_DrawMaskedColumn` clears the mask for every column it draws. Planes are drawn before masked
   sprites, so a thing in front of a hole stays in front of it. A mask of its own and no colour kept free in the palette: a sprite point can have
   any colour. A frame without a hole costs one integer compare for each plane in `R_DrawPlanes` and a scan of the 256 palette entries; the pictures are byte for byte those of the build before.
2. For k = 1, 2, ...: while a point is masked and level k is known (`below_passes`, `pov_control.c`), the 48 x 48 sectors take the kinds of level k (floor
   heights of the kinds *minus k x 128*, which is the eye raised by k storeys without letting the eye pass the ceiling at 512; the sidedefs'
   textures and the floors' flats chosen by the same rule as for the viewer's level, with k in the salt of the world position hash so that the levels
   do not look alike; the ceilings high and dark), the things of the level stand in the sector lists, the picture is drawn again from the same eye
   into the buffer, and **only the masked points** are copied. A point that is a hole of level k stays masked for pass k + 1. Before the first pass
   everything the passes change is saved, after the last one put back exactly: floor and ceiling heights and pictures of the sectors (the
   floors of the cells that travel, as they are at that moment), top and bottom textures of the sidedefs, and the head of each sector's
   thing list (the things of the viewer are not linked and relinked: their order stays). The clock, the travelling cells and the wing beats of the
   viewer's level are not read or changed by a pass.
3. Outline and stroke passes run once, on the combined picture: the id buffer of level k carries `k << 8` more than its own ids, so two walls of two levels are
   two wall planes. The rim of a hole gets its line by itself where the surfaces differ (a flat dark against a floor); inside the fill is one tone, so
   there is no noise. With a theme the darkest colour is the colour of the outline, so a line on a level below shows as that tone among the floor's.

**Not done:** a pass draws the whole picture; clipping it to the columns and rows that hold masked points was not built (it would need a change in
every column drawer of the engine; the passes stop when no point is masked). What a ray sees below a hole is what the pixel mask lets through: the ray is not stopped by the side walls of the shaft, which would
be the thickness of a floor that has none.

### Measured (`python3 tools/measure_below.py`, 200 pictures, 3 runs, this machine, ms a picture without writing it)

The hole is 7 x 6 cells ahead of the camera and covers 17 to 22 % of the picture; the levels between the first hole and the last level are open
(holes all over), so each level counted is really drawn; each level has a few walls, towers and two things; the camera turns a little.

| size | theme | no hole | 1 level seen | 2 levels | 3 levels |
|---|---|---|---|---|---|
| 672 x 324 | none | 0.89 | 1.65 | 2.11 | 2.56 |
| 672 x 324 | wueste | 4.01 | 5.66 | 6.29 | 6.91 |
| 1280 x 800 | none | 4.04 | 6.33 | 7.76 | 9.29 |
| 1280 x 800 | wueste | 16.26 | 20.91 | 23.23 | 25.58 |

A level seen costs 0.5 to 2 ms at 672 x 324 and 1.5 to 5 ms at 1280 x 800; the first pass costs more than the later ones (the buffer is copied
and the sectors are saved once).

### Tests

    python3 -m unittest tests.test_below
    make -C doomgeneric -f Makefile.headless SANITIZE=1
    POV_SANITIZED=1 POV_BIN=$PWD/doomgeneric/cosmergon-pov-headless-sanitize python3 -m unittest tests.test_below tests.test_control

`tests/test_below.py`: no hole means the pictures of the build before the holes (byte for byte; reference `out/old/pov-before-holes` or `POV_OLD_BIN`,
skipped when absent) and levels below without a hole change nothing; the fill and the known and unknown levels; a thing below shows inside the hole and nowhere
else; two stacked holes show a thing two levels down, and a floor on level 1 hides it; a wall's top is seen from above; a wall and a thing on the viewer's
level stay in front of a hole; after removing the holes and clearing the levels the pictures equal a run that never had them (with travelling cells and a
flier meanwhile); the outline; the invalid lines. `tests/test_control.py` feeds the new lines to its fuzz (valid and invalid), also under the sanitizers. The scenes there run with the
default pit: the picture outside the hole's see-through area is the picture without the hole except for the pit's break face (`FOOTPRINT`); the test of the line
of the outline runs with `-pov-hole-edge 0` (nothing outside changes) and with the pit (a few points of line on the outer side of the edge, all touching the area).

`tests/test_hole_edge.py` (`python3 -m unittest tests.test_hole_edge`; `POV_OLD_BIN` the build before the edge, default `out/old/pov-0f58f0d`): `-pov-hole-edge 0` gives the pictures of
that build byte for byte (three scenes, with and without a theme); without a build before, a flat hole is one colour and nothing else changes; the default is the pit; bad words stop the program;
the far wall's break face lies under the ground line of the far edge; a theme without the templates has the heap's face and no rim; the templates make the textures; the rim hides a figure
under the hole at its pieces and shows it in its gaps (themes with a rim pattern of the test: closed, every second block, open); a sprite in the picture does not change the rim; a single hole
is not hidden by its rim; a body and the camera over the hole stand on the ground; a hole that comes or goes ends as the snap and as the plain ground.

## Picture size (package P5)

The renderer draws in the size of the window, one point a pixel, square points, from 160 x 100 up to
1280 x 800. Without a choice nothing changes: 320 x 200, shown 2 x as 640 x 400, byte for byte the old
pictures (checked against the previous build for the three themes and none, with and without things, 7
views: identical hashes).

    doomgeneric/cosmergon-pov-headless ... -pov-control -pov-size 672x324   # fixed at the start
    size 672 324                                                            # a control line, any time
    # the window build (doomgeneric_pov.c) takes the size of its window at the start and after every resize

- **Way:** the arrays of the renderer and `I_VideoBuffer` are sized for 1280 x 800 (`POV_MAX_W/H`, i_video.h);
  the picture is `pov_view_w x pov_view_h`, tightly packed at the start of the buffer, its row distance
  is the run time variable `pov_stride` (= its width with `-pov-control`, 320 otherwise; r_draw.c,
  `R_InitBuffer`). `R_ExecuteSetViewSize` (the way Doom changes its view size) rebuilds the tables on a
  change, in the next frame. Doom's own user interface keeps `SCREENWIDTH` x `SCREENHEIGHT` = 320 x 200
  (not reached with `-pov-control`; without the switch the old demo mode runs as before). No memory is
  asked for per frame: everything is static, sized for the maximum.
- **Limits of the size:** 160 x 100 .. 1280 x 800. Upper: the arrays and 1 MB of buffer, the highest
  numbers in the fixed-point arithmetic (below) and 3 MB for a picture; 1280 x 800 is what the device's
  window can reach with room to spare and keeps the angle table (8192 fine angles, 2048 across the 90
  degrees) at about one fine angle per point at the picture's edge: wider would be coarser than a point.
  Lower: 160 x 100 is half of Doom's own, the smallest picture in which a cell is still a block.
  A size outside is rejected: a `size` line like any bad line (counted, nothing changes), `-pov-size`
  stops the program with a message. The window does not follow it either way: above the limits it gets the picture of its
  shape ("Rise and sink", P8), below the minimum it says so once on stderr, counts, and SDL stretches the last picture.
- **Shape and angle:** the horizontal angle stays 90 degrees (`FIELDOFVIEW`), the vertical one is what the
  shape gives. Doom's projection already uses one scale for both directions (`FixedMul(world, rw_scale)`
  and `centerxfrac`), so the points are square; there is no 1.2 factor in the renderer (it lived only in
  the CRT's screen). `tests/test_size.py` measures it: a cell of 128 x 128 x 128 units seen straight on
  from 256 and 384 units has the same width and height in points (within 2) in 7 shapes (672 x 324,
  1280 x 640, 1280 x 800, 200 x 800, 160 x 100, 320 x 200, 900 x 300) and the expected position (eye line
  at row h / 2). An odd width is covered to its last column (`centerxfrac` is half the width in 16.16;
  upstream cut it to a whole number and left the last column undrawn: found by comparing a size change
  against a fresh run). An odd height puts the horizon half a point above the middle.
- **What follows the size in the renderer** (every change marked `// cosmergon-pov:` and equal to upstream
  at 320 x 200):
  - visplane rows are 16 bit (`top`/`bottom`, empty = `POV_VP_EMPTY` 0xffff; upstream byte, 0..254, too
    small for 800 rows);
  - the largest scale of a wall (upstream 64 points a unit) and the nearest thing (upstream 4 units)
    scale with `viewwidth / 320` (`pov_max_wall_scale`, `pov_minz`), so the fixed-point numbers derived from
    a scale (tops and bottoms, texture steps, a sprite's top) stay in the range they have at 320;
  - the light: a wall's or thing's light index uses the scale normalised to 320 (`R_LightIndex`), the
    floor's light uses 320 / 2 in `R_InitLightTables`: light by distance, whatever the size;
  - the sky (**without a theme**; with a theme the sky is drawn per point, see "The sky" below and ignore the
    sun remarks here, which are SUPERSEDED by it): its 100 rows above the horizon always cover the upper half of the picture
    (`pov_sky_iscale` = 200 / viewheight texels a row; upstream `pspriteiscale` follows the width, and in
    a tall picture the sky would run out and tile). The sky texture is 1024 x 128 and is enlarged by the
    picture: the sun is an ellipse of width : height = (w / 256) : (h / 200), 1.25 at 1280 x 800 and 1.6 at
    672 x 324, and its edge shows the steps of the texture;
  - spans wider than 320 points use `R_DrawSpanFine` (full 16.16 position): the old 6.10 bit step is
    cut to 1/1024 texel, which over 1280 points drifts a texel or more (about 12 points of a floor joint at
    the bottom edge);
  - range checks of the column and span drawers are against the picture, not the buffer.
- **Outline:** 1 point from 160 to 900 wide, 2 points above (`POV_OUTLINE_WIDE_FROM` 901): looked at in
  `out/muster-fein`, 1 point is delicate at 1280 (0.16 percent of the height) and the same weight as the
  old line at 672 x 324 (0.31 percent); 2 points at 1280 x 640 have it. The second point grows into the
  surface the first one lies in (same class), so the line stays outside the faces.
- **Themes:** (the numbers below are from before package P6; for the lines of the variants see "Themes")
  joints are 1 texel; they vanish at 1280 / (q + 1) units (`FOLD_Q`: floor 7 = 160 units, walls
  3 = 320). A 1 texel line across the view (a floor joint) is thinner than one row beyond
  sqrt(eye height * w / 2) units (41 units: 117 at 672 wide); beyond that it breaks into dashes
  (looked at: fold 213 shows dashes at 672, 160 is clean). Wall seams are wider than a point up to
  w / 2 units. With the old 2 texel joints at 320 and a theme made by this generator, the joints are
  thin there; the default size without a theme is unchanged.

### Measured (`python3 tools/measure_size.py`, 400 pictures, 3 runs, this machine, ms per picture
without writing it: control lines, renderer, outline, conversion to RGB)

| Size | Theme | Mean | Slowest | Mean before P6 | Slowest before P6 |
|---|---|---|---|---|---|
| 320 x 200 (default, shown 640 x 400) | none | 0.55 | 2.44 | 0.54 | 2.41 |
| 320 x 200 | wueste | 1.78 | 4.41 | 1.13 | 3.17 |
| 672 x 324 | none | 1.12 | 3.02 | 1.10 | 2.79 |
| 672 x 324 | wueste | 4.03 | 7.49 | 3.01 | 5.85 |
| 1280 x 800 | none | 4.41 | 8.39 | 4.44 | 7.48 |
| 1280 x 800 | wueste | 15.47 | 25.06 | 13.69 | 23.59 |

(Re-measured 2026-11-21 with the scene of before, `scene(rich=False)`, `tools/measure_size.py`; the themed pictures cost
more by the 256 texel textures and the span drawer's wider flats; without a theme the fast span loop of before is
kept, `R_DrawSpanFine`.)

The step at 35 a second is 28.6 ms. Memory: 134 MB of address space (the visplane array), 22 MB resident
at 1280 x 800.

### Tests

    python3 -m unittest tests.test_size      # option, `size` line, aspect, limits at 1280 x 800, loud overflow
    POV_SANITIZED=1 POV_BIN=$PWD/doomgeneric/cosmergon-pov-headless-sanitize python3 -m unittest tests.test_size

The window build is not tested here (SDL2 was not installed; the file passes `gcc -fsyntax-only` against a
stub of the SDL2 declarations it uses and has not run).

## Effects

Three lines of cos20 #923 and two of cos20 #1254 (`blast`, `throw`, one word `blast`) make what the server knows visible in the
first-person view. Each has its capability word (`plague`, `flare`, `comet`, `blast`, "Capabilities"); a program built with `make -f Makefile.headless NO_EFFECTS=1` (binary `cosmergon-pov-headless-noeffects`,
`capabilities-noeffects`) has none of them: the lines are unknown lines (rejected, counted) and its pictures are the old ones
(`tests/test_effects.py`, `Gate`). A line is at most ten fields now (the comet's has nine). The pictures need a theme; without one the
lines are taken and only the flare shows (tint, no sun, no sparks).

**Pictures.** Own work of the project (the graphics workshop's renders: `plague_floor`, `plague_cell`, `comet_model`, the sun), reduced by
`python3 tools/make_effects.py <picture-dir>` to templates of palette indices (`assets/surfaces/plague_{floor,cell}-p{0,1,2}.png`,
`assets/effects/{comet-*,sun-p*,spark-*}.png`, the format of the figures). The layout has no grey role and no free index (all 256 are used), so the plague and the smoke take the ramp of
the hazed navies (`theme_art.I_NAVYF`, indices 226..231: the project's navy mixed towards the horizon, a dusty grey that leans a little to the
horizon colour of the theme; they are only colours in a texture or a sprite, outside the haze groups), so a plague is a grey coat on a sand ground. The fire is
the brightest the layout has: the sun disc's near white, the band's gold and the wall's tone (in `wueste` a terracotta, there is no pure
orange in it; `gelbestadt` and `blaustadt` have an orange own colour). `make_theme.py` puts them in:
textures `PLX0..2`, `PLY0..2` and flats `PLF0..2` for the plague, the sprite `MISL` A..H for the comet, the lumps `POVSUN0..2` and
`POVSPK0..2` for the flare. A theme PWAD grows by about 0.4 MB (317,504 bytes of the new lumps and the six patches of the plague faces).

**Plague** (`plague x y mask`). A square with a mask wears the plague instead of its own look: bit 0 on open ground (and a door) the
floor flat, bit 1 on a cell, own, wall or tower the faces and the top. It creeps: the three phases follow the clock,
`POV_PLAGUE_BEAT` = 21 steps (0.6 s) each, a square a phase ahead of the next by its world position. Mask 0 gives the square its look back
(byte for byte). The mask belongs to the square, not to its kind: a block that is taken away and set again stays plagued. The faces are
256 texels over 128 units; a wall of 64 units shows the upper half of the texture (the plague grows from the foot of a face: on a wall it
stays under the shown part).

**Flare** (`flare s`). The strength follows s at most as fast as a swing of `POV_FLARE_SWING` = 105 steps (3 s) takes, so the fade in is
3 s and the fade out after `flare 0` too. It is the palette: gold (`0xffc46a`) mixed in up to 28 percent and 10 percent overexposed, in 32
steps (`pal_apply`; each step is under 3 percent of the light). With a theme: the sun disc on the sky (`POV_SUN_AZIMUTH` 50 degrees,
`POV_SUN_ELEVATION` 17, 14 degrees wide, only on sky points, so clouds and walls cover it), three pulse phases 0, 1, 2, 1, sparks and a
crackle of short jagged lines in from the edges. Everything that is not the slow ramp changes on one clock: a beat of `POV_FLARE_BEAT` = 12
steps, 2.9 a second at 35 steps a second, under the 3 flashes a second of WCAG 2.3.1 (`tests/test_effects.py`, `Flare`: no window of one
second has more than three changed pictures, and each change lies on the beat).

**Comet** (`comet <id> x0 y0 z0 x1 y1 z1 ms`). Up to four comets at a time (a fifth is taken and not drawn). The head flies along the line
in `ms`, from the time the line comes; the same id again starts over, `comet <id> end` takes it away. x and y are squares as in `cell`
(the centre of the square; they may lie outside the window), z is in storeys of 128 units over the camera's level. The head is the sprite
`MISL` A (fire, about 6 m high), behind it on the line six more: fire, fire, light smoke, light smoke, dark smoke, dark smoke, each in
the picture of the render. They are things of their own (not the ids 0..255), linked into the sector of their point every picture. The
head and the trail are cut by walls like any sprite. When the head reaches z = 0 it is the impact: head and trail are gone and a flash
(`MISL` H) stands for `POV_COMET_FLASH` = 14 steps (0.4 s), not nearer than `POV_COMET_FLASH_NEAR` = 640 units (a flash that near would fill the picture; at 640 units it covers half a percent of it, measured). A line whose z never reaches 0 flies to its end and stays there until `end`.
**The hole is not drawn here:** it comes from the `cell` lines, the program fakes nothing.

**Tests.** `python3 -m unittest tests.test_effects`: the lines (good, 28 bad ones, a bad line changes nothing), the gate (the build without
the words ignores them all, the file beside it lacks them), the plague (visible, removal restores the picture, the two bits, creeping
in three phases and no faster than the beat, the same lines again, kind changes, no theme), the flare (a 3 s ramp up and down and the old
picture back byte for byte, gold, strength, the sun where the sun is and nowhere else, the pulse bound, the constants held against the
theme, no theme), the comet (flies and comes down, the speed is the line's, the flash and under a fifth of the picture, `end`, the same
id again, no hole of its own, no theme, five comets), the pictures in the theme. `tests/test_kinds.py` has the probes.

**Throw** (`throw <id> <x0> <y0> <ms>`). The thing `id` flies for `ms` from `x0 y0` to its own place and lies there. The ground plan
is a straight line; the height is the line from 44 units over the floor at the start to the floor at the end, plus a parabola of
64 units in the middle. A new `thing` line in flight moves the end, the clock goes on; `gone` ends it; the same line again starts over.
Afterwards the pictures are those without the line. Its shadow is that of a thing in the air. Nearer to the camera than 96 units it
is not drawn (seen by the thrower the flight starts in the eye).

**Explosion** (`blast <x> <y> <n>`). On the ground at `x y`, at most four at a time (a fifth takes the place of the oldest). Times in
steps (35 a second), 57 in all; directions come from the place, the same lines give the same pictures.

| Steps | What |
|---|---|
| 0..2 | the flash (`MISL` H): not nearer than 256 units, not sooner than 12 steps after the last (under three a second, WCAG 2.3.1) |
| 0..15 | fire, small, large, small, rising from 20 to 80 units; not nearer than 96 units; from strength 2 two more balls |
| 8..50 | dark smoke, small, large, rising to 150, dissolving; from strength 4 a second column |
| 4..56 | four puffs of dust (six from strength 4) along the ground, 30 to 130 units out, fast then slow, dissolving |
| 0..31 | four chunks (six from strength 4) in an arc, gone when they touch the ground |

At most 20 pieces each. Nearer than 192 units only the small pictures of fire, smoke and dust are used (the large ones would cover
the view); smoke, dust and chunks are not drawn nearer than 64 units. Without a theme the lines are taken and nothing is drawn.

**Collapse** (no line). A cell that begins to travel from `wall` to `rubble` raises a puff at its foot on the camera's side (34 steps,
the cells start 0..5 steps apart). The cells of a tower (`tower` to `tower_down`) come down as one: a grey cloud on the top of each that
sinks with it, a puff at each side that has no other cell of the tower (50 steps), three chunks a cell from the top, outward. At most
40 pieces at once; when the cells that fall together need more, every second one raises dust. What falls keeps its look until it is
down ("Rise and sink"). No dust when the window is set anew (start, `origin`), when another field is shown (`world`) or with `-pov-rise 0`.

**When the window moves** (`origin`), an explosion, a flight and the dust that is on its way keep their place in the world; what then lies
outside the window is over. Another field (`world`) ends them. Over a hole all of it stands on the ground of the level, not in the pit.

**Pictures of the explosion.** The sprite `BEXP` A..L, made by `make_theme.py` without new renders: two chunks in the tones of the
wall, the dust small and large (the comet's light smoke, smaller, flatter, in the tones of the ground), the large dust, the dark and the
light smoke each half and a quarter (every second, every fourth point), two chunks in the tones of the tower. Flash, fire and both
smokes are those of `MISL`.

**Cost.** An explosion of strength 9 while a tower of four cells and a wall of sixteen come down, ms a picture without writing it, median of
3 runs, against the build without the effects: 672 x 324 4.7 (4.2), 1280 x 800 19.3 (17.4).

**Tests.** `python3 -m unittest tests.test_blast`: the lines, the flight (start, height, end, a new place, `gone`, the thrower's view),
the explosion (flash, dust, the old picture, strength, three flashes a second, the near limits, five at once, over a hole, live), the
dust of a wall and a tower and where there is none, the look of what falls, a window that moves meanwhile, a full window.
