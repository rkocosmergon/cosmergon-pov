// Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
//
// This program is free software; you can redistribute it and/or
// modify it under the terms of the GNU General Public License
// as published by the Free Software Foundation; either version 2
// of the License, or (at your option) any later version.
//
// This program is distributed in the hope that it will be useful,
// but WITHOUT ANY WARRANTY; without even the implied warranty of
// MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
// GNU General Public License for more details.
//
// cosmergon-pov: control channel (see pov_control.h and COSMERGON.md).
//
// The level is loaded once (the fixed 48 x 48 map). After that no game tic runs any more:
// no thinkers, no player logic, no specials. This file turns text lines into changes of
// sector floors, side textures, a pool of display-only things and the player's position,
// and draws the view with R_RenderPlayerView() only (no status bar, no HUD, no menu).

#include <ctype.h>
#include <errno.h>
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "doomdef.h"
#include "doomstat.h"
#include "d_loop.h"
#include "g_game.h"
#include "hu_stuff.h"
#include "i_swap.h"
#include "i_system.h"
#include "i_video.h"
#include "info.h"
#include "m_argv.h"
#include "m_fixed.h"
#include "p_local.h"
#include "p_mobj.h"
#include "r_data.h"
#include "r_draw.h"
#include "r_main.h"
#include "r_sky.h"
#include "r_state.h"
#include "r_things.h"
#include "tables.h"
#include "v_patch.h"
#include "w_wad.h"
#include "z_zone.h"

#include "pov_control.h"
#include "pov_astro.h"
#include "pov_shadow.h"
#include "pov_sky.h"

extern int numflats;        // r_data.c: the picture number numflats is the hole

// ---------------------------------------------------------------------------------------
// Measures. Must equal tools/pov_measures.py (tests/test_control.py compares them).
// ---------------------------------------------------------------------------------------
#define POV_H_EMPTY   0
#define POV_H_WALL    64
#define POV_H_CELL    128
#define POV_H_RING    128           // the field's rim: one storey (4 m)
#define POV_H_TOWER   147
#define POV_H_RUBBLE  16            // a wall or a tower blown up: under the engine's step of 24 and far under the eye (tools/pov_measures.py H_RUBBLE)
#define POV_RUBBLE_STEP 8           // a heap, not a slab: each cell of rubble is 16, 24 or 32 high by its world position, under the eye (#969)
#define POV_RUBBLE_LEVELS 3
#define POV_EYE       41            // eye height above the floor of the cell the camera is in
#define POV_CELL_SIZE 128           // units
#define POV_CEIL_SKY    512         // the ceiling of every cell but a recess: the sky
#define POV_CEIL_ALCOVE 70          // a bunk: 2.2 m (konzept-wand-kojen-schacht 2.4)
#define POV_CEIL_SHAFT  109         // a shaft portal: 3.4 m (2.5)
#define POV_LIFT_MIN    (-512)      // `shaft`: the floor of a shaft, units
#define POV_LIFT_MAX    100
#define POV_ORIGIN    (-3072)       // world coordinate of the south-west corner of the window

// The rim ring (COSMERGON.md, "The field's rim"): K_RING is a plain stretch, K_ALCOVE a bunk, K_SHAFT_LO and K_SHAFT_HI the
// two cells of a shaft portal (the one with the lower world coordinate along the wall, and the other).
// K_RUBBLE, K_TOWER_DOWN: the floor of a wall and of a tower blown up, low enough to look and walk over ("Rubble").
// K_HOLE: a floor of no thickness at the height of the empty cell; the levels below show through it ("Holes and the levels below").
// K_DOOR: the door in the middle of a standing wall: the ground of the field with a gate of bars towards open ground ("Doors").
// K_DOOR_OPEN: such a door while a body of the field's owner touches it: its gate sinks into the floor (cos20 #969 T5).
enum { K_EMPTY = 0, K_CELL, K_WALL, K_TOWER, K_OWN, K_RING, K_ALCOVE, K_SHAFT_LO, K_SHAFT_HI, K_HOLE, K_RUBBLE, K_TOWER_DOWN, K_DOOR,
       K_DOOR_OPEN, K_COUNT };

// Look of each kind. `lower` is the lower wall texture seen on the four edges of a cell of this
// kind, `flat` its floor (top face). All names exist in freedoom1.wad (tests check this).
// Texture heights are 128 so that a step of up to 147 units stays inside one texture repeat.
// With a theme (a PWAD with a POVTHEME lump) the walls take `theme_x` on the two edges that face
// east or west and `theme_y` on those that face north or south (two shades of one role, so the
// edges of a block show); the flats keep their names (the theme's own flat range holds them).
static const struct
{
    const char *name;
    const char *lower;
    const char *flat;
    int         height;
    const char *theme_x;
    const char *theme_y;
    int         ceiling;                // height of the ceiling (units); POV_CEIL_SKY = the sky, 512
} s_kind[K_COUNT] = {
    { "empty", "STARTAN3", "FLOOR4_8", POV_H_EMPTY, "PEX", "PEY", POV_CEIL_SKY },   // the state of the generated map
    { "cell",  "A-CAMO1",  "GRASS1",   POV_H_CELL,  "PCX", "PCY", POV_CEIL_SKY },
    { "wall",  "A-BRICK1", "FLAT10",   POV_H_WALL,  "PWX", "PWY", POV_CEIL_SKY },
    { "tower", "STONE2",   "FLAT5_4",  POV_H_TOWER, "PTX", "PTY", POV_CEIL_SKY },
    { "own",   "A-CAMO2",  "GRASS2",   POV_H_CELL,  "POX", "POY", POV_CEIL_SKY },   // a cell of the viewer's own
    // the rim ring: without a theme with the lump POVRING it looks like a wall, one storey high
    { "ring",     "A-BRICK1", "FLAT10", POV_H_RING, "PWX", "PWY", POV_CEIL_SKY },
    { "alcove",   "A-BRICK1", "FLAT10", POV_H_EMPTY, "PWX", "PWY", POV_CEIL_ALCOVE },
    { "shaftlo",  "A-BRICK1", "FLAT10", POV_H_EMPTY, "PWX", "PWY", POV_CEIL_SHAFT },
    { "shafthi",  "A-BRICK1", "FLAT10", POV_H_EMPTY, "PWX", "PWY", POV_CEIL_SHAFT },
    // the hole: the walls of the empty cell; its floor is no flat (variants: hole_variants), the renderer fills it (r_plane.c)
    { "hole",     "STARTAN3", "FLOOR4_8", POV_H_EMPTY, "PEX", "PEY", POV_CEIL_SKY },
    // rubble and the stump of a tower: low floors; without the lump POVRUB they look like the wall and the tower they were
    { "rubble",     "A-BRICK1", "FLAT10",  POV_H_RUBBLE, "PWX", "PWY", POV_CEIL_SKY },
    { "tower_down", "STONE2",   "FLAT5_4", POV_H_RUBBLE, "PTX", "PTY", POV_CEIL_SKY },
    // the door of a standing wall: the floor of the empty cell; the gate is the masked texture POV_GATE on its edges
    { "door",       "STARTAN3", "FLOOR4_8", POV_H_EMPTY, "PEX", "PEY", POV_CEIL_SKY },
    { "door_open",  "STARTAN3", "FLOOR4_8", POV_H_EMPTY, "PEX", "PEY", POV_CEIL_SKY },
};

// Things: the sprite and frame of each kind, and how high its origin floats above the floor of its cell
// (units). A sprite with 8 rotations shows the facing; one with a single look (rotation 0: BPAK, POL5) does not turn.
// A theme brings the figures of the game (tools/figures.py, one picture a rotation, the same names); without a theme
// the IWAD's sprites stand in, and the lumps used are checked by tests/test_kinds.py.
//   marauder  TROO A  the imp, 48 x 60 units (body radius 0.6 m)
//   monster   BOSS A  the baron, 49 x 69, horned and broad (radius 0.9 m, the largest body); the own figure is 3.7 m high
//   bird      HEAD A  the cacodemon, a round flier 63 x 66; it floats: origin 40 above the floor, so its
//                     lowest point (5 under the origin) is 35 clear of the ground, about the eye (41), and
//                     its top (61 over the origin) is 101, under the 128 of a cell; the own figure has its origin at
//                     its lowest point (the loot it carries), so 40 clear of the ground and 95 at the top
//   corpse    POL5 A  a pool of blood: lies on the floor, one look from every side (the own figure is a fallen marauder)
//   loot      BPAK A  a backpack
//   bomb, mega_bomb, mine  BAR1, FCAN, SMIT A  what a program with `deployable` is told about: small, lie on the floor,
//                     one look from every side (a theme brings their own pictures)
// The last column is the motion (COSMERGON.md, "Own figures", "Flying and perching"): a flier is in the air while its
// position changes and perches on the floor when it stands; its table lift is the height of its flight. A walker shows a
// walking cycle while its position changes (only with the fight, COSMERGON.md, "Walking and fighting").
typedef enum { MOTION_NONE, MOTION_FLIER, MOTION_WALKER } motion_t;
static const struct
{
    const char *name;
    spritenum_t sprite;
    int         frame;
    int         lift;
    motion_t    motion;
} s_thing_kind[] = {
    { "marauder", SPR_TROO, 0,  0, MOTION_WALKER },
    { "loot",     SPR_BPAK, 0,  0, MOTION_NONE },
    { "monster",  SPR_BOSS, 0,  0, MOTION_WALKER },
    { "bird",     SPR_HEAD, 0, 40, MOTION_FLIER },
    { "corpse",   SPR_POL5, 0,  0, MOTION_NONE },
    { "bomb",      SPR_BAR1, 0,  0, MOTION_NONE },
    { "mega_bomb", SPR_FCAN, 0,  0, MOTION_NONE },
    { "mine",      SPR_SMIT, 0,  0, MOTION_NONE },
};
#define THING_KINDS ((int)(sizeof(s_thing_kind) / sizeof(s_thing_kind[0])))

// ---------------------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------------------
static int s_theme_on = 0;               // theme_init: the pictures are the theme's
static int s_live = 0;
static int s_ready = 0;
static int s_done = 0;
static int s_quit = 0;
static int s_input_done = 0;             // end of input reached, no line left
static int s_dirty = 0;                  // changed since the last drawn frame
static int s_live_t0 = 0;                // I_GetTimeMS at the start (the clouds' live clock)
static unsigned long s_pending = 0;      // frames still to draw for `next`
static unsigned long s_lines = 0;
static unsigned long s_rejected = 0;
static int s_summary_done = 0;

static unsigned char s_kind_of[POVC_CELLS];     // the kind a cell has (its target; the floor may still travel), see eff_kind
static unsigned char s_req[POVC_CELLS];         // the kind the last `cell` / `row` line asked for
static unsigned char s_cover[POVC_CELLS];       // 1: the cell lies behind a recess and is a wall (the back of a bunk or a shaft)
static short s_covering[POVC_CELLS];            // the cell that this recess cell covers (its outer neighbour), -1 none
static signed char s_open[POVC_CELLS];          // a recess: the direction (0 east, 1 west, 2 north, 3 south) of the field, -1 unknown
static short s_lift[POVC_CELLS];                // a shaft cell: its floor in units (`shaft` line)
static fixed_t s_floor[POVC_CELLS];             // the floor the cell has now (travelling or at rest)
static fixed_t s_tgt[POVC_CELLS];               // the floor it travels to
static int s_world_dim = 128;                   // `world`: the field's size in cells (the rim lies at -1 and dim)
static short s_ceil_flat = 0;                   // the ceiling of a recess

// Rise and sink (COSMERGON.md, "Rise and sink"): a floor never jumps, except when the window is set anew.
// A moving cell has a start height, a target height, a start step and a length in steps. The clock counts
// engine steps (35 a second): one drawn frame in blocking mode, the wall clock in live mode.
#define POV_RISE_MAX_MS     10000       // -pov-rise limit
#define POV_RISE_DEFAULT_MS 1200        // the iso client's cell animation
#define POV_STEPS_PER_SEC   35
#define POV_SNAP_LIVE_STEPS 18          // live: a reset window is filled within this many steps (~0.5 s)
static int s_rise_steps = 0;            // steps of a travel of POV_H_CELL units; 0 = no animation
static unsigned long s_step = 0;        // the clock
static unsigned s_clock_ms = 0;         // live: I_GetTimeMS at the last clock update
static unsigned s_clock_frac = 0;       // live: milliseconds * 35 not yet turned into a step
static fixed_t s_rise_from[POVC_CELLS];
static fixed_t s_rise_to[POVC_CELLS];
static unsigned long s_rise_t0[POVC_CELLS];
static int s_rise_len[POVC_CELLS];
static short s_moving[POVC_CELLS];      // the cells that travel (the only ones looked at in a step)
static short s_moving_at[POVC_CELLS];  // position in s_moving, -1 = at rest
static int s_moving_n = 0;
static unsigned char s_look_of[POVC_CELLS];     // the kind whose look the cell wears now
static int s_trace = 0;                         // POV_RISE_TRACE set: one stderr line per frame and raised cell
static unsigned long s_trace_frame = 0;
// The "snap": while the window is set anew (the start, or `origin`) the cells it is filled with take their height
// at once. s_snap_todo marks the cells not yet written since the reset.
static int s_snap = 1;
static int s_snap_started = 0;
static unsigned long s_snap_step = 0;
static int s_snap_left = POVC_CELLS;
static unsigned char s_snap_todo[POVC_CELLS];
// Variants (a theme with a POVX lump, see theme_init): which look a cell wears is picked from its WORLD
// position, so it stays the same when the 48 x 48 window moves over the field (`origin` line).
#define POV_SLOTS 16
static short s_texnum[K_COUNT][POV_SLOTS][2];   // [kind][slot][0 = edge facing east/west, 1 = north/south]
static short s_flatnum[K_COUNT][POV_SLOTS][4];  // [kind][slot][edge bits: 1 = joint on the west edge, 2 = on the south edge]
static int s_origin_x = 0;               // world coordinates of cell 0, 0 of the window
static int s_origin_y = 0;
static short s_facing[POVC_CELLS][4];    // side index of the cell's sidedef facing east/west/north/south

// A flier's looks (frames of its sprite, a theme with own figures brings all four; otherwise frame 0 stays).
enum { LOOK_GLIDE = 0, LOOK_UP = 1, LOOK_DOWN = 2, LOOK_PERCHED = 3, LOOKS = 4 };
// Timing in engine steps (35 a second, the clock of "Rise and sink"; blocking mode: one step a frame).
#define POV_FLY_HOLD_STEPS 28           // a flier perches when its position did not change for this long: 0.8 s, four
                                        // lines of the slowest writer (5 a second; a moving thing changes every line)
#define POV_AIR_STEPS      28           // landing and take-off take this long (0.8 s), eased like a cell's travel
#define POV_BEAT_STEPS     10           // one wing beat: 10 steps = 3.5 beats a second
#define POV_BOB_STEPS      49           // one swing up and down: 1.4 s
#define POV_BOB_UNITS      6            // its height: +-6 units (19 cm)

// Walking and fighting (COSMERGON.md, "Walking and fighting"). Built with -DPOV_NO_FIGHT the program has none of it: no walking,
// no pose, `shot` and `hit` are unknown lines, and the capabilities file lacks the word `fight` (Makefile.headless NO_FIGHT=1).
#ifdef POV_NO_FIGHT
#define POV_FIGHT_ON 0
#else
#define POV_FIGHT_ON 1
#endif
// The three effects of cos20 #923 (COSMERGON.md, "Effects"): `plague`, `flare`, `comet`. Built with -DPOV_NO_EFFECTS the program has none
// of them: the lines are unknown lines and the capabilities file lacks the three words (Makefile.headless NO_EFFECTS=1).
#ifdef POV_NO_EFFECTS
#define POV_EFFECTS_ON 0
#else
#define POV_EFFECTS_ON 1
#endif
#define POV_MS_STEPS(ms)   (((ms) * POV_STEPS_PER_SEC + 500) / 1000)
// The HUD (COSMERGON.md, "HUD"). Built with -DPOV_NO_HUD the program has no `hud` lines (unknown lines) and no key H, and the
// capabilities file lacks the word `hud` (Makefile.headless NO_HUD=1).
#ifdef POV_NO_HUD
#define POV_HUD_ON 0
#else
#define POV_HUD_ON 1
#endif
#define POV_HUD_CHARS     40                    // characters shown of a text; longer text is cut
#define POV_HUD_PANEL_PERCENT 80                // how much of the panel colour the panel lays over the picture
#define POV_HUD_ROWS_MIN  4
#define POV_HUD_ROWS_MAX  200
#define POV_HUD_SAY_STEPS POV_MS_STEPS(6000)    // `say` is shown this long (6 s), then it is gone
// Falling (COSMERGON.md, "Falling"). Built with -DPOV_NO_FALL the program has no height of the feet: `cam` and `thing` take no z, and
// the capabilities file lacks the word `fall` (Makefile.headless NO_FALL=1).
#ifdef POV_NO_FALL
#define POV_FALL_ON 0
#else
#define POV_FALL_ON 1
#endif
#define POV_FALL_GLIDE_STEPS POV_MS_STEPS(400)   // a height is reached 0.4 s after the line that names it (linear, so a steady fall stays steady)
#define POV_FALL_LOOK_STEPS  POV_WALK_HOLD_STEPS // the fall look ends this long after the last lowering (the rule "stands" of the walk)
#define POV_Z_CAM_MIN   (-128)          // `cam`: the feet over the floor of the shown level, units
#define POV_Z_CAM_MAX   128
#define POV_Z_THING_MIN (-2048)         // `thing`
#define POV_Z_THING_MAX 128
// The marauder's looks (frames of its sprite, a theme with the strip of ten brings all): A idle, B..G the walking cycle, H fire,
// I hit, J fall (shown later, with the height from the stream). The bird's fifth look is its strike.
// K..N (a theme with the strip of fourteen) are the four pictures of its dying: from standing (K) to lying (N); the corpse (POL5) follows N.
enum { WALK_LOOKS = 6, LOOK_WALK0 = 1, LOOK_FIRE = 7, LOOK_HIT = 8, LOOK_FALL = 9, MARAUDER_LOOKS = 10, LOOK_ATTACK = 4, BIRD_LOOKS = 5,
       LOOK_DIE0 = 10, DIE_LOOKS = 4, MARAUDER_DIE_LOOKS = 14 };
// The monster's looks (a theme with the strip of twelve brings all; with one look it shows no motion): A idle, B..E the walking cycle
// (4 pictures), F..H its attack (wind up, thrust, back; spread over the pose after `shot`), I..L its dying (sag, tip, fall, lying).
enum { MONSTER_LOOKS = 12, MONSTER_WALK_LOOKS = 4, LOOK_M_ATTACK0 = 5, M_ATTACK_LOOKS = 3, LOOK_M_DIE0 = 8 };
enum { KIND_MARAUDER = 0, KIND_MONSTER = 2, KIND_CORPSE = 4 };   // the indices in s_thing_kind
#define POV_MONSTER_BEAT_STEPS 8        // one picture of the monster's walking cycle: 8 steps (229 ms), the cycle of four 0.91 s
#define POV_DIE_STEPS       POV_MS_STEPS(120)   // one picture of the dying (and of the rising: the same four backwards)
enum { POSE_NONE = 0, POSE_SHOT, POSE_HIT };
#define POV_WALK_BEAT_STEPS 5           // one picture of the walking cycle: 5 steps (143 ms), the cycle of six 0.86 s
#define POV_WALK_HOLD_STEPS 14          // a walker stands when its position did not change for this long: 0.4 s, two lines of the slowest writer
#define POV_FIRE_STEPS      POV_MS_STEPS(300)   // the pose after `shot` (marauder fire, bird attack)
#define POV_HIT_STEPS       POV_MS_STEPS(250)   // the pose after `hit`
#define POV_TRACE_STEPS     POV_MS_STEPS(120)   // the trace of a shot is seen this long
#define POV_FLASH_FRAME     2           // steps a picture of the muzzle flash is seen (two pictures: 4 steps = 114 ms)
#define POV_TRACE_RANGE     384         // units: 12 m, the longest trace
#define POV_TRACE_PIECE     32          // units: one vissprite (r_things.h POV_TRACE_SEGMENTS pieces make the range)
#define POV_RAY_STEP        2           // units: the wall test along the trace
#define POV_MUZZLE_MARAUDER_H   40      // units over the floor: the height of the gun (the eye is 41)
#define POV_MUZZLE_MARAUDER_FWD 20      // units in front of the origin (the body's radius is 19)
#define POV_MUZZLE_MONSTER_H    60
#define POV_MUZZLE_MONSTER_FWD  30

typedef struct
{
    int           used;
    int           linked;
    int           kind;                 // index in s_thing_kind
    int           pose;                 // POSE_*: a shot or a hit seen until pose_until
    unsigned long pose_until;
    unsigned      seed;                 // the id: keeps a flock from beating in step
    fixed_t       moved_x, moved_y;     // where the last line left it
    unsigned long moved_step;           // the clock when its position last changed
    int           air;                  // 0 perched .. POV_AIR_STEPS in flight, as it was at air_step
    unsigned long air_step;
    int           shown_look;           // what the last drawn frame showed (live mode: is a new frame due?)
    int           shown_lift;
    fixed_t       z_from, z_to;         // the height of the feet over the floor (`thing` z): the glide from z_from at z_t0 to z_to
    unsigned long z_t0;
    unsigned long fall_until;           // the fall look is shown while the step is below this
    int           die_kind;             // the kind that dies or rises here (KIND_MARAUDER, KIND_MONSTER)
    int           die_dir;              // +1 a marauder or monster that fell (its kind is `corpse`, its sprite still the marauder's), -1 a corpse that rises, 0 none
    long          die_t0;               // (signed: a running animation taken over can start before step 0) the step of the first picture of the dying (or the rising)
    angle_t       die_angle;            // the way it faced when it fell
    fixed_t       shown_z;
    unsigned long fly_t0, fly_len;      // `throw`: the flight's first step and its length in steps (0: it lies or stands)
    fixed_t       fly_x, fly_y, fly_z;  // where the flight starts
    mobj_t        mo;
} pov_thing_t;

static pov_thing_t s_things[POVC_MAX_THINGS];

// The camera's feet over the floor (`cam` z), glided like a thing's. s_cam_hold: the shown level changed (`world`), the next
// height stands at once.
static fixed_t s_cam_from = 0, s_cam_to = 0, s_cam_shown = 0;
static unsigned long s_cam_t0 = 0;
static int s_cam_hold = 0;
static int s_world_at[4] = { 0, 0, 0, 0 };

// A height at the clock: linear from `from` at t0 to `to` after POV_FALL_GLIDE_STEPS.
static fixed_t z_glide(fixed_t from, fixed_t to, unsigned long t0, unsigned long step)
{
    const long long n = POV_FALL_GLIDE_STEPS;
    const unsigned long k_raw = step - t0;
    const long long k = k_raw > (unsigned long)n ? n : (long long)k_raw;

    return (fixed_t)(from + ((long long)to - from) * k / n);
}

// The levels below the viewer's (lines `below <k> ...`, k = 1 directly below). Index 0 is not used. A level is `known` once a
// line other than `clear` was accepted for it; the passes of "Holes and the levels below" draw known levels only.
typedef struct
{
    unsigned char used;
    unsigned char kind;                 // index in s_thing_kind
    fixed_t       x, y;
    angle_t       angle;
} below_thing_t;

static unsigned char s_below_kind[POVC_BELOW_MAX + 1][POVC_CELLS];
static below_thing_t s_below_thing[POVC_BELOW_MAX + 1][POVC_MAX_THINGS];
static unsigned char s_below_known[POVC_BELOW_MAX + 1];

// ---------------------------------------------------------------------------------------
// Mode switches
// ---------------------------------------------------------------------------------------
int POV_ControlEnabled(void)
{
    static int cached = -1;

    if (cached < 0)
    {
        cached = M_CheckParm("-pov-control") > 0;
    }
    return cached;
}

void POV_ControlSetLive(int live)
{
    s_live = live != 0;
}

int POV_ControlIsLive(void)
{
    return s_live;
}

int POV_ControlDone(void)
{
    return s_done;
}

void POV_ControlSummary(FILE *out)
{
    if (!POV_ControlEnabled() || s_summary_done)
    {
        return;
    }
    s_summary_done = 1;
    fprintf(out, "control: lines=%lu rejected=%lu\n", s_lines, s_rejected);
    if (POV_ShadowRebuilds() > 0)
    {
        fprintf(out, "shadow: maps=%d\n", POV_ShadowRebuilds());      // how many times the map of the cells was built (COSMERGON.md)
    }
}

// ---------------------------------------------------------------------------------------
// Picture size (pov_view_w x pov_view_h, i_video.c). Without a choice the engine draws 320 x 200
// and the platform layer shows it twice as large (640 x 400), the way it always did. A choice (the
// `size` line, -pov-size, or the window's own size) draws exactly that many points, shown 1 : 1.
// ---------------------------------------------------------------------------------------
extern boolean setsizeneeded;

int POV_ControlRequestSize(int width, int height)
{
    if (width < POV_MIN_W || width > POV_MAX_W || height < POV_MIN_H || height > POV_MAX_H)
    {
        return 0;
    }
    if (width != pov_view_w || height != pov_view_h || pov_out_scale != 1)
    {
        pov_view_w = width;
        pov_view_h = height;
        pov_out_scale = 1;
        if (s_ready)
        {
            R_SetViewSize(11, 0);       // takes effect in the next frame (render_frame)
        }
        s_dirty = 1;
    }
    return 1;
}

// A platform layer that follows its window (doomgeneric_pov.c): the window's size in pixels. Inside the limits it is
// the picture size (as POV_ControlRequestSize). Above them in one or both axes the picture is the largest one that
// lies inside the limits and has the window's shape (the window shows it stretched, the points stay square to
// within half a point of rounding). Below the minimum, or a shape that no picture inside the limits has (a side
// would fall under its minimum), nothing changes. Returns 0 nothing taken, 1 taken as it is, 2 taken fitted.
int POV_ControlFitSize(int width, int height)
{
    long long w = width, h = height, fw, fh;

    if (w < POV_MIN_W || h < POV_MIN_H)
    {
        return 0;
    }
    if (w <= POV_MAX_W && h <= POV_MAX_H)
    {
        return POV_ControlRequestSize(width, height);
    }
    if (w * POV_MAX_H > h * POV_MAX_W)      // wider than the limits' shape: the width is the limit
    {
        fw = POV_MAX_W;
        fh = (h * POV_MAX_W + w / 2) / w;
    }
    else
    {
        fh = POV_MAX_H;
        fw = (w * POV_MAX_H + h / 2) / h;
    }
    if (fw < POV_MIN_W || fh < POV_MIN_H || fw > POV_MAX_W || fh > POV_MAX_H)
    {
        return 0;
    }
    return POV_ControlRequestSize((int)fw, (int)fh) ? 2 : 0;
}

// -pov-size <w>x<h>: exactly two whole numbers in range, else the program stops (a wrong command
// line is a mistake of the caller, not a line to skip).
static void size_from_command_line(void)
{
    int i = M_CheckParmWithArgs("-pov-size", 1);
    const char *text;
    char *end = NULL;
    long w, h;

    if (i <= 0)
    {
        return;
    }
    text = myargv[i + 1];
    errno = 0;
    w = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != 'x' || !isdigit((unsigned char)text[0]))
    {
        I_Error("pov-control: -pov-size needs <width>x<height>, got '%s'", text);
    }
    text = end + 1;
    h = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || !isdigit((unsigned char)text[0]))
    {
        I_Error("pov-control: -pov-size needs <width>x<height>, got '%s'", myargv[i + 1]);
    }
    if (!POV_ControlRequestSize((int)(w > 100000 ? 100000 : w), (int)(h > 100000 ? 100000 : h)))
    {
        I_Error("pov-control: -pov-size %ldx%ld is outside %dx%d .. %dx%d", w, h,
                POV_MIN_W, POV_MIN_H, POV_MAX_W, POV_MAX_H);
    }
}

// ---------------------------------------------------------------------------------------
// World changes
// ---------------------------------------------------------------------------------------
static short tex_num(const char *name)
{
    char buf[16];

    snprintf(buf, sizeof(buf), "%s", name);
    return (short)R_TextureNumForName(buf);
}

static short flat_num(const char *name)
{
    char buf[16];

    snprintf(buf, sizeof(buf), "%s", name);
    return (short)R_FlatNumForName(buf);
}

// Direction d: 0 east (+x), 1 west, 2 north (+y), 3 south. Returns the neighbour or -1.
static int neighbour(int cell, int d)
{
    int x = cell % POVC_GRID;
    int y = cell / POVC_GRID;

    switch (d)
    {
    case 0: return x + 1 < POVC_GRID ? cell + 1 : -1;
    case 1: return x > 0 ? cell - 1 : -1;
    case 2: return y + 1 < POVC_GRID ? cell + POVC_GRID : -1;
    default: return y > 0 ? cell - POVC_GRID : -1;
    }
}

static int opposite(int d)
{
    return d ^ 1;
}

// Hash of a world cell, a salt tells the uses apart (murmur3 finaliser; the same on every machine).
static unsigned mix32(unsigned h)
{
    h ^= h >> 16;
    h *= 0x85EBCA6Bu;
    h ^= h >> 13;
    h *= 0xC2B2AE35u;
    h ^= h >> 16;
    return h;
}

static unsigned cell_hash(int wx, int wy, unsigned salt)
{
    return mix32(mix32((unsigned)wx * 0x9E3779B1u + salt * 0x7FEB352Du) ^ ((unsigned)wy * 0x846CA68Bu + salt));
}

// The long joints of the ground sit on cell edges. A joint runs along a line of cells (four in a row share the
// decision, a zone of four by four cells says how many lines it has: calm zones and dense ones), with a gap
// now and then; whichever cell is next to an edge, it is the cell on the east / north side that draws it.
// Bit 1: a joint on the west edge, bit 2: on the south edge.
static int ground_edges(int wx, int wy)
{
    static const int lines_of_zone[8] = { 1, 1, 2, 3, 3, 4, 5, 6 };      // of 8 lines per zone, by the zone's hash
    const int zone = (int)(cell_hash(wx >> 2, wy >> 2, 103) >> 9 & 7);
    const int have = lines_of_zone[zone];
    int edges = 0;

    if ((int)(cell_hash(wx, wy >> 2, 102) >> 9 & 7) < have && (cell_hash(wx, wy, 100) >> 9 & 7) != 0)
    {
        edges |= 1;
    }
    if ((int)(cell_hash(wx >> 2, wy, 104) >> 9 & 7) < have && (cell_hash(wx, wy, 101) >> 9 & 7) != 0)
    {
        edges |= 2;
    }
    return edges;
}

static int is_recess(int kind)
{
    return kind == K_ALCOVE || kind == K_SHAFT_LO || kind == K_SHAFT_HI;
}

static int is_shaft(int kind)
{
    return kind == K_SHAFT_LO || kind == K_SHAFT_HI;
}

// The kind a cell really has: the one asked for, but behind a recess it is the rim (the back wall of a bunk or a shaft:
// nothing exists beyond the rim, the neighbour is raised to the height of the rim and looks like it).
static int eff_kind(int cell)
{
    const int k = s_req[cell];

    if (s_cover[cell] && s_kind[k].height < POV_H_RING)
    {
        return K_RING;
    }
    return k;
}

// The edge of a hole ("Holes and the levels below"): the floor of a hole lies `s_edge_depth` units under the ground (-pov-hole-edge
// <depth>, default POV_EDGE_DEFAULT; 0 = off: the hole's floor is the ground's and no edge or rim is made, every picture is the one of
// the build before). The edge towards open ground (an empty cell, a door) is then a broken face of its own (POVBRKX/POVBRKY of a
// theme, else the face of the rubble), and on an edge towards an empty cell stands a low broken rim, a masked middle texture like the
// gate of a door (POVRIMA/B/C of a theme, `rim_set`; a theme without them: no rim). The rim stops no body.
#define POV_EDGE_DEFAULT 16
#define POV_EDGE_MAX     96
static int s_edge_depth = POV_EDGE_DEFAULT;

// The height of a kind at a world position, in units: rubble and a stump are heaps, one of POV_RUBBLE_LEVELS heights per cell
// chosen by the world position (a cell keeps its height when the window moves); every other kind has its one height.
static int kind_height(int kind, int wx, int wy)
{
    if (kind == K_RUBBLE || kind == K_TOWER_DOWN)
    {
        return POV_H_RUBBLE + POV_RUBBLE_STEP * (int)((cell_hash(wx, wy, 977u) >> 8) % POV_RUBBLE_LEVELS);
    }
    if (kind == K_HOLE)
    {
        return -s_edge_depth;       // probe -pov-hole-edge: the floor of a hole lies this far under the ground (0 without the switch)
    }
    return s_kind[kind].height;
}

// The floor a kind gives a cell: a shaft's is set by `shaft`.
static fixed_t want_height(int cell, int kind)
{
    if (is_shaft(kind))
    {
        return (fixed_t)s_lift[cell] * FRACUNIT;
    }
    return (fixed_t)kind_height(kind, s_origin_x + cell % POVC_GRID, s_origin_y + cell / POVC_GRID) * FRACUNIT;
}

// The floor a body stands on over a cell: its sector's. Over a hole with a break edge (-pov-hole-edge) it is the ground of the
// level, not the pit's floor: the bridge's z is counted from the floor of the shown level, and a body over a hole is in the air
// over it, not sunk by the depth of the pit (the pit's floor stays the line under which a sunk body is cut, `povfloor`).
static fixed_t body_floor(const sector_t *sector)
{
    if (s_edge_depth > 0 && s_kind_of[sector - sectors] == K_HOLE)
    {
        return 0;
    }
    return sector->floorheight;
}

// Floor and ceiling of the cell's sector. A recess has a ceiling of its own (not the sky): the wall above its opening
// is drawn by the engine up to the top of the rim (r_segs.c, POV_CAP).
static void sector_apply(int cell)
{
    sector_t *sector = &sectors[cell];
    const int ceiling = s_kind[s_kind_of[cell]].ceiling;

    sector->floorheight = s_floor[cell];
    sector->ceilingheight = ceiling * FRACUNIT;
    sector->ceilingpic = ceiling == POV_CEIL_SKY ? skyflatnum : s_ceil_flat;
}

// Gives one cell the look of a kind: its floor flat, and the lower texture on the sidedef of
// each neighbour that faces it. The wall texture of a step is the lower texture of the sidedef
// on the LOWER side (r_segs.c R_StoreWallRange: the seg's own sidedef, drawn when the back floor
// is higher). So the texture seen from outside a cell of kind K sits on the neighbour's side.
// Doors ("Doors"): an edge between a door and open ground (empty or a hole) carries a gate of bars, the masked middle
// texture POV_GATE on both of its sidedefs, from the floor up to the top of the wall. It is drawn and seen through; it
// stops nothing (the program never stops a body: the server says where it stands, and the owner's bodies pass).
#define POV_GATE      "POVGATE"   // a theme's gate (tools/make_theme.py gate_patch)
#define POV_GATE_IWAD "MIDBARS3"  // without a theme: the bars of the IWAD
static short s_gate_tex = -2;           // texture number of the gate; -2 before the first look, -1 none
// The gate of a door cell sinks into the floor while the cell is K_DOOR_OPEN and rises while it is K_DOOR, in POV_GATE_MS
// (as fast as the iso client's cell, which takes POV_RISE_DEFAULT_MS for a step of POV_H_CELL); at once in the snap or
// without animation (-pov-rise 0). Below the floor the engine draws nothing of it (r_segs.c: the masked column is clipped
// to the floor of the opening); fully down it is taken off the edge.
#define POV_GATE_MS 500
static unsigned char s_gate_down[POVC_CELLS];   // units the gate of the cell is sunk: 0 shut .. POV_H_WALL down
static unsigned char s_gate_want[POVC_CELLS];
static short s_gate_moving[POVC_CELLS];         // the door cells whose gate moves
static unsigned char s_gate_listed[POVC_CELLS];
static int s_gate_moving_n = 0;
static unsigned long s_gate_at = 0;             // the clock at the last step of the gates

static int is_door(int k)
{
    return k == K_DOOR || k == K_DOOR_OPEN;
}

static int gated(int a, int b)
{
    const int open_a = a == K_EMPTY || a == K_HOLE;
    const int open_b = b == K_EMPTY || b == K_HOLE;
    return (is_door(a) && open_b) || (is_door(b) && open_a);
}

// Hangs the gate on the edge of the cell towards direction d, sunk as far as the gate of the door cell of the two is, or
// takes it down; an edge without a gate is left as it is.
static void gate_set(int cell, int d, int on)
{
    const int other = neighbour(cell, d);
    const int pair[2] = { s_facing[cell][d], s_facing[other][opposite(d)] };
    const int down = s_gate_down[is_door(s_look_of[cell]) ? cell : other];
    int i;

    if (s_gate_tex == -2)
    {
        s_gate_tex = (short)R_CheckTextureNumForName(POV_GATE);
        if (s_gate_tex < 0)
        {
            s_gate_tex = (short)R_CheckTextureNumForName(POV_GATE_IWAD);
        }
    }
    if (s_gate_tex < 0)
    {
        return;
    }
    for (i = 0; i < 2; i++)
    {
        side_t *side = &sides[pair[i]];

        if (on && down < POV_H_WALL)
        {
            side->midtexture = s_gate_tex;
            // the middle texture hangs from the lower ceiling (the sky); moved down so its top row is the top of the wall,
            // less what the gate has sunk
            side->rowoffset = (fixed_t)(POV_H_WALL - down - POV_CEIL_SKY) * FRACUNIT;
        }
        else if (on)
        {
            side->midtexture = 0;       // all down
            side->rowoffset = 0;
        }
        else if (side->midtexture == s_gate_tex)
        {
            side->midtexture = 0;
            side->rowoffset = 0;
        }
    }
}

// The lower texture is pegged to the higher floor (no ML_DONTPEGBOTTOM on any line): its top row
// lies on the top edge of the cell, so a travelling cell carries its texture with it.
// The upper texture of the same sidedef is the wall over the opening of a recess (the lines carry ML_DONTPEGTOP: the
// top row of the texture lies on the top of the rim). A shaft is framed in gold: its lintel, and the side walls
// inside it (the rim cells next to it); its back wall is the rim like any other.
// Where the gate of a cell is to go: down for an open door, up for a shut one, nowhere for any other cell (its next door
// starts shut). In the snap or without animation it is there at once, else it moves (gate_update).
static void gate_aim(int cell, int kind)
{
    s_gate_want[cell] = (unsigned char)(kind == K_DOOR_OPEN ? POV_H_WALL : 0);
    if (!is_door(kind) || s_snap || s_rise_steps == 0)
    {
        s_gate_down[cell] = s_gate_want[cell];
        return;
    }
    if (s_gate_down[cell] != s_gate_want[cell] && !s_gate_listed[cell])
    {
        if (s_gate_moving_n == 0)
        {
            s_gate_at = s_step;
        }
        s_gate_listed[cell] = 1;
        s_gate_moving[s_gate_moving_n++] = (short)cell;
    }
}

// The gates that move, a step on: each by the units of the steps since the last; their edges get the new height.
static void gate_update(void)
{
    const int per_step = (POV_H_WALL * 1000 + POV_GATE_MS * POV_STEPS_PER_SEC - 1) / (POV_GATE_MS * POV_STEPS_PER_SEC);
    const unsigned long passed = s_step - s_gate_at;
    int i = 0;

    if (s_gate_moving_n == 0 || passed == 0)
    {
        return;
    }
    s_gate_at = s_step;
    while (i < s_gate_moving_n)
    {
        const int cell = s_gate_moving[i];
        const long way = (long)(passed > POV_H_WALL ? POV_H_WALL : passed) * per_step;
        const int now = s_gate_down[cell];
        const int want = s_gate_want[cell];
        int d;

        s_gate_down[cell] = (unsigned char)(want > now ? (now + way > want ? want : now + way)
                                                       : (now - way < want ? want : now - way));
        for (d = 0; d < 4; d++)
        {
            if (neighbour(cell, d) >= 0)
            {
                gate_set(cell, d, gated(s_look_of[cell], s_kind_of[neighbour(cell, d)]));
            }
        }
        s_dirty = 1;
        if (s_gate_down[cell] == want)
        {
            s_gate_listed[cell] = 0;
            s_gate_moving[i] = s_gate_moving[--s_gate_moving_n];
            continue;
        }
        i++;
    }
}

// ---- the hole's edge (see s_edge_depth) ----
#define POV_RIM_LOOKS 3
static short s_rim_tex[POV_RIM_LOOKS] = { -2, -2, -2 };     // textures of the rim; -2 before the first look, -1 none
static short s_break_tex[2] = { -2, -2 };                   // the break's faces (east/west edge, north/south edge)
static unsigned char s_was_hole[POVC_CELLS];                // the cell was last looked at as a hole

// Does a cell of this kind stand on the ground (height 0), so that an edge of a hole towards it is a drop of s_edge_depth?
static int is_ground_kind(int kind)
{
    return kind == K_EMPTY || kind == K_DOOR || kind == K_DOOR_OPEN;
}

// The face of the broken floor: the theme's (POVBRKX/Y), else the face of the rubble (the look chosen by the world position of the
// hole cell whose edge it is). The lower texture hangs from the top edge, as the faces of a heap do.
static short edge_break_tex(int wx, int wy, int d)
{
    if (s_break_tex[0] == -2)
    {
        s_break_tex[0] = (short)R_CheckTextureNumForName("POVBRKX");
        s_break_tex[1] = (short)R_CheckTextureNumForName("POVBRKY");
    }
    if (s_break_tex[d >> 1] > 0)
    {
        return s_break_tex[d >> 1];
    }
    return s_texnum[K_RUBBLE][cell_hash(wx, wy, (unsigned)K_HOLE * 8 + (unsigned)d + 311u) >> 8 & (POV_SLOTS - 1)][d >> 1];
}

// The hash of an edge of a hole: by the world position of the HOLE cell and the side of it, so both cells of the edge agree.
static unsigned edge_pick(int hole_cell, int hole_dir)
{
    return cell_hash(s_origin_x + hole_cell % POVC_GRID, s_origin_y + hole_cell / POVC_GRID, 1500u + (unsigned)hole_dir) >> 8;
}

// The look of the rim of an edge: one of POV_RIM_LOOKS (a, b, c) or -1, none (one edge in three: a closed row of pieces round a
// hole looks like a fence, and a single hole would be hidden by it). Chosen by `edge_pick`, so a cell keeps its look when the window
// moves.
static int rim_look(unsigned pick)
{
    const int v = (int)(pick % 9);

    return v < 3 ? -1 : (v - 3) / 2;
}

// Where along the edge the texture starts: one of eight places, so that neighbouring edges of one look are not the same piece.
static fixed_t edge_offset(unsigned pick)
{
    return (fixed_t)((pick >> 4) % 8) * 16 * FRACUNIT;
}

// The rim of the edge between a hole and an empty cell: the middle texture of both sidedefs of the line. It hangs from the ceiling;
// moved down so that its lowest row is the ground (the texture is as high as the lumps reach).
static void rim_set(int cell, int d, int on, int cell_is_hole)
{
    const int other = neighbour(cell, d);
    const int pair[2] = { s_facing[cell][d], s_facing[other][opposite(d)] };
    const unsigned pick = edge_pick(cell_is_hole ? cell : other, cell_is_hole ? d : opposite(d));
    const int look = on ? rim_look(pick) : -1;
    short tex = -1;
    int i;

    if (s_rim_tex[0] == -2)
    {
        static const char *const names[POV_RIM_LOOKS] = { "POVRIMA", "POVRIMB", "POVRIMC" };

        for (i = 0; i < POV_RIM_LOOKS; i++)
        {
            s_rim_tex[i] = (short)R_CheckTextureNumForName((char *)names[i]);
        }
    }
    if (look >= 0)
    {
        tex = s_rim_tex[look];
    }
    for (i = 0; i < 2; i++)
    {
        side_t *side = &sides[pair[i]];
        int j, is_rim = 0;

        for (j = 0; j < POV_RIM_LOOKS; j++)
        {
            is_rim |= side->midtexture == s_rim_tex[j] && s_rim_tex[j] > 0;
        }
        if (tex > 0)
        {
            side->midtexture = tex;
            side->rowoffset = (fixed_t)((int)(textureheight[tex] >> FRACBITS) - POV_CEIL_SKY) * FRACUNIT;
        }
        else if (is_rim)
        {
            side->midtexture = 0;
            side->rowoffset = 0;
        }
    }
}

// The line between the cell and its neighbour in direction d: the texture's start along the edge, for an edge of a hole towards
// open ground (both sidedefs), else none (the start the map gave: 0).
static void edge_offset_set(int cell, int d, int kind, int ok)
{
    const int other = neighbour(cell, d);
    const int edge = (is_ground_kind(kind) && ok == K_HOLE) || (kind == K_HOLE && is_ground_kind(ok));
    const fixed_t at = edge ? edge_offset(edge_pick(kind == K_HOLE ? cell : other, kind == K_HOLE ? d : opposite(d))) : 0;

    sides[s_facing[cell][d]].textureoffset = at;
    sides[s_facing[other][opposite(d)]].textureoffset = at;
}

// The grey plague (cos20 #923, "Effects"): `plague x y mask` (bit 0 the floor, bit 1 the block standing on it). A square with a mask wears
// the theme's plague textures (PLX/PLY0..2 for the faces, PLF0..2 for the floor) instead of its own; the three phases creep with the
// clock, POV_PLAGUE_BEAT steps each (0.6 s), a square a phase ahead of the next by its world position. Without a theme: no picture.
#define POV_PLAGUE_BEAT 21
static unsigned char s_plague[POVC_CELLS];
static int s_plague_n = 0;              // squares with a mask
static int s_plague_phase = 0;          // the global phase the squares were looked at last
static short s_plague_tex[3][2];
static short s_plague_flat[3];
static int s_plague_art = -1;           // -1 not looked for yet, 0 the theme has none, 1 it has

static int plague_art(void)
{
    if (s_plague_art < 0)
    {
        s_plague_art = s_theme_on && W_CheckNumForName("PLF0") >= 0 && R_CheckTextureNumForName("PLX0") >= 0;
        if (s_plague_art)
        {
            int p;

            static const char *const x[3] = { "PLX0", "PLX1", "PLX2" }, *const y[3] = { "PLY0", "PLY1", "PLY2" };
            static const char *const f[3] = { "PLF0", "PLF1", "PLF2" };

            for (p = 0; p < 3; p++)
            {
                s_plague_tex[p][0] = tex_num(x[p]);
                s_plague_tex[p][1] = tex_num(y[p]);
                s_plague_flat[p] = flat_num(f[p]);
            }
        }
    }
    return s_plague_art;
}

static int plague_phase_of(int wx, int wy)
{
    return (s_plague_phase + (int)(cell_hash(wx, wy, 555u) >> 8) % 3) % 3;
}

static int plague_block(int kind)
{
    return kind == K_CELL || kind == K_WALL || kind == K_TOWER || kind == K_OWN;
}

static void relook_neighbours(int cell);

static void set_look(int cell, int kind)
{
    int d;
    sector_t *sector = &sectors[cell];

    const int wx = s_origin_x + cell % POVC_GRID;
    const int wy = s_origin_y + cell / POVC_GRID;
    const int fk = is_recess(kind) || is_door(kind) ? K_EMPTY : kind;  // a recess and a door stand on the ground of the field
    int edges = 0;

    s_look_of[cell] = (unsigned char)kind;
    gate_aim(cell, kind);
    if (fk == K_EMPTY)
    {
        edges = ground_edges(wx, wy);
    }
    sector->floorpic = s_flatnum[fk][cell_hash(wx, wy, (unsigned)fk * 8 + 7) >> 8 & (POV_SLOTS - 1)][edges];
    if (POV_EFFECTS_ON && s_plague[cell] && plague_art()
        && (((s_plague[cell] & 1) && (kind == K_EMPTY || is_door(kind))) || ((s_plague[cell] & 2) && plague_block(kind))))
    {
        sector->floorpic = s_plague_flat[plague_phase_of(wx, wy)];
    }
    for (d = 0; d < 4; d++)
    {
        int other = neighbour(cell, d);

        if (other >= 0)
        {
            unsigned slot = cell_hash(wx, wy, (unsigned)kind * 8 + (unsigned)d) >> 8 & (POV_SLOTS - 1);
            short tex = s_texnum[kind][slot][d >> 1];
            short top = tex;
            const int ok = s_kind_of[other];

            if (is_shaft(kind))
            {
                tex = top = s_texnum[K_SHAFT_LO][slot][d >> 1];
            }
            else if (is_shaft(ok) && s_open[other] >= 0 && d != s_open[other] && (kind == K_RING || kind == K_ALCOVE))
            {
                tex = s_texnum[K_SHAFT_LO][slot][d >> 1];       // the side wall of a shaft
            }
            else if (is_shaft(ok) && s_open[other] >= 0 && d == opposite(s_open[other]) && kind == K_EMPTY)
            {
                tex = s_texnum[K_SHAFT_LO][slot][d >> 1];       // the sill: the wall under the opening is the shaft's
            }
            if (s_edge_depth > 0 && ok == K_HOLE && is_ground_kind(kind))
            {
                tex = top = edge_break_tex(s_origin_x + other % POVC_GRID, s_origin_y + other / POVC_GRID, opposite(d));
            }
            if (POV_EFFECTS_ON && (s_plague[cell] & 2) && plague_block(kind) && plague_art())
            {
                tex = top = s_plague_tex[plague_phase_of(wx, wy)][d >> 1];
            }
            sides[s_facing[other][opposite(d)]].bottomtexture = tex;
            sides[s_facing[other][opposite(d)]].toptexture = top;
            gate_set(cell, d, gated(kind, ok));
            if (s_edge_depth > 0)
            {
                rim_set(cell, d, (kind == K_EMPTY && ok == K_HOLE) || (kind == K_HOLE && ok == K_EMPTY), kind == K_HOLE);
                edge_offset_set(cell, d, kind, ok);
            }
        }
    }
    if (s_edge_depth > 0 && (kind == K_HOLE) != (s_was_hole[cell] != 0))
    {
        // the cell became a hole or stopped being one: its neighbours write the faces of its sidedefs anew
        s_was_hole[cell] = (unsigned char)(kind == K_HOLE);
        relook_neighbours(cell);
    }
    s_dirty = 1;
}

static void moving_remove(int cell)
{
    int at = s_moving_at[cell];

    if (at >= 0)
    {
        int last = s_moving[--s_moving_n];

        s_moving[at] = (short)last;
        s_moving_at[last] = (short)at;
        s_moving_at[cell] = -1;
    }
}

// Ends the travel of a cell where it stands: the floor is at its target; a cell that sank to nothing
// now looks empty, a wall or a tower that came down like its rubble.
static void rise_finish(int cell)
{
    s_floor[cell] = s_rise_to[cell];
    sector_apply(cell);
    moving_remove(cell);
    if (s_look_of[cell] != s_kind_of[cell])
    {
        set_look(cell, s_kind_of[cell]);
    }
    s_dirty = 1;
}

// Is the cell written in the snap (the window is being set anew)? Marks it as written.
static int snap_takes(int cell)
{
    if (!s_snap)
    {
        return 0;
    }
    if (!s_snap_started)
    {
        s_snap_started = 1;
        s_snap_step = s_step;
    }
    if (s_snap_todo[cell])
    {
        s_snap_todo[cell] = 0;
        if (--s_snap_left == 0)
        {
            s_snap = 0;
        }
    }
    return 1;
}

// The window is set anew (start, `origin`): everything stands where it goes, and the snap opens.
static void snap_open(void)
{
    int i;

    for (i = 0; i < POVC_CELLS; i++)
    {
        s_snap_todo[i] = 1;
    }
    s_snap_left = POVC_CELLS;
    s_snap = 1;
    s_snap_started = 0;
}

// The walls and towers that begin to come down, for the dust of the next picture (dust_update): 1 a wall, 2 a tower.
// s_dust_hold: another field is shown (`world`), what changes until the next picture is not a collapse.
static unsigned char s_fall_new[POVC_CELLS];
static int s_fall_new_n = 0;
static int s_dust_hold = 0;

// Brings a cell to the kind and floor it should have (eff_kind, want_height). A cell whose height changes travels from the
// height it has now to the new one; one that already has both, or any cell in the snap (`immediate`), changes nothing
// on the way. A rising cell wears the look of its new kind from the first step; a cell that sinks to nothing
// and a wall or a tower that comes down keep their look until they are down; any other change between two raised kinds takes the new look at once and the
// height travels; a change between kinds of one height (cell and own) is at once. The ceiling of a recess is at once.
static void settle(int cell, int immediate)
{
    const int kind = eff_kind(cell);
    const fixed_t target = want_height(cell, kind);
    const fixed_t now = s_floor[cell];
    long long dist;
    int steps, was_hole, falls;

    if (immediate || s_rise_steps == 0)
    {
        moving_remove(cell);
        s_kind_of[cell] = (unsigned char)kind;
        s_floor[cell] = s_tgt[cell] = target;
        sector_apply(cell);
        set_look(cell, kind);
        return;
    }
    if (kind == s_kind_of[cell] && target == s_tgt[cell])
    {
        return;
    }
    was_hole = s_kind_of[cell] == K_HOLE;
    falls = (s_kind_of[cell] == K_WALL && kind == K_RUBBLE) || (s_kind_of[cell] == K_TOWER && kind == K_TOWER_DOWN);
    if (POV_EFFECTS_ON && !s_dust_hold && falls)
    {
        s_fall_new_n += s_fall_new[cell] == 0;
        s_fall_new[cell] = kind == K_RUBBLE ? 1 : 2;
    }
    s_kind_of[cell] = (unsigned char)kind;
    s_tgt[cell] = target;
    sector_apply(cell);
    if (target == now)
    {
        moving_remove(cell);
        set_look(cell, kind);
        return;
    }
    dist = target > now ? (long long)target - now : (long long)now - target;
    // the speed is the same for every kind (POV_H_CELL units in s_rise_steps), so a reversal takes the time of
    // the way that is left
    steps = (int)((dist * s_rise_steps + (long long)POV_H_CELL * FRACUNIT - 1) / ((long long)POV_H_CELL * FRACUNIT));
    if (steps < 1)
    {
        steps = 1;
    }
    s_rise_from[cell] = now;
    s_rise_to[cell] = target;
    s_rise_t0[cell] = s_step;
    s_rise_len[cell] = steps;
    if (s_moving_at[cell] < 0)
    {
        s_moving_at[cell] = (short)s_moving_n;
        s_moving[s_moving_n++] = (short)cell;
    }
    if ((kind != K_EMPTY && kind != K_HOLE && !falls) || (s_edge_depth > 0 && (kind == K_HOLE || was_hole)))
    {
        // a hole that comes or goes has the look of its new kind (and its break and rim) from the first step, the floor travels
        // the depth of the pit meanwhile; a cell that sinks to nothing, or falls to rubble, keeps its look until it is down
        set_look(cell, kind);
    }
    s_dirty = 1;
}

// A recess (bunk, shaft) lies in the rim; its back is the cell on the other side from the field. The field's size and
// place come from `world` (dim) and `origin` (the world coordinate of window cell 0, 0; the bridge sends the field's x as
// world x and the negated field y as world y): the rim is the world column -1 (opens east) and dim (west), the world row
// 1 (opens south, the north wall) and -dim (opens north). -1: not a recess or not on the rim.
static int recess_open(int cell, int kind)
{
    const int wx = s_origin_x + cell % POVC_GRID;
    const int wy = s_origin_y + cell / POVC_GRID;

    if (!is_recess(kind))
    {
        return -1;
    }
    if (wx == -1) return 0;
    if (wx == s_world_dim) return 1;
    if (wy == 1) return 3;
    if (wy == -s_world_dim) return 2;
    return -1;
}

// Brings the cell behind a recess up to date (a wall) and lets go of the one that it covered before.
static void cover_refresh(int cell)
{
    const int open = recess_open(cell, s_req[cell]);
    const int outer = open >= 0 ? neighbour(cell, opposite(open)) : -1;
    const int old = s_covering[cell];

    s_open[cell] = (signed char)open;
    if (old == outer)
    {
        return;
    }
    s_covering[cell] = (short)outer;
    if (old >= 0)
    {
        s_cover[old] = 0;
        settle(old, s_snap);
    }
    if (outer >= 0)
    {
        s_cover[outer] = 1;
        settle(outer, s_snap);
    }
}

static void relook_neighbours(int cell)
{
    int d;

    for (d = 0; d < 4; d++)
    {
        int other = neighbour(cell, d);

        if (other >= 0)
        {
            set_look(other, s_look_of[other]);
        }
    }
}

// The cell takes its kind at once: no travel.
static void set_kind_now(int cell, int kind)
{
    s_req[cell] = (unsigned char)kind;
    cover_refresh(cell);
    settle(cell, 1);
}

// Sets the kind of one cell (the lines `cell` and `row`).
static void set_kind(int cell, int kind)
{
    const int was = is_shaft(s_req[cell]);
    const int immediate = snap_takes(cell);

    if (kind == s_req[cell] && !immediate)
    {
        return;
    }
    s_req[cell] = (unsigned char)kind;
    cover_refresh(cell);
    settle(cell, immediate);
    if (was || is_shaft(kind))
    {
        relook_neighbours(cell);      // the faces next to a shaft are gold
    }
}

// `shaft <x> <y> <height>`: the floor of the shaft that has the cell (both of its cells), in units.
static void shaft_set(int cell, int h)
{
    s_lift[cell] = (short)h;
    settle(cell, s_snap);
}

static void shaft_line(int cell, int h)
{
    int d;
    const int kind = s_req[cell];

    shaft_set(cell, h);
    for (d = 0; d < 4; d++)
    {
        int other = neighbour(cell, d);

        if (other >= 0 && is_shaft(s_req[other]) && is_shaft(kind) && s_req[other] != kind)
        {
            shaft_set(other, h);
        }
    }
}

// The floor of a travelling cell at the clock: smoothstep 3t^2 - 2t^3 in integers (t = k / n), exact at both
// ends, monotone, never outside [from, to].
static fixed_t rise_height(int cell)
{
    const unsigned long k_raw = s_step - s_rise_t0[cell];
    const long long n = s_rise_len[cell];
    const long long k = k_raw > (unsigned long)n ? n : (long long)k_raw;
    const long long delta = (long long)s_rise_to[cell] - s_rise_from[cell];

    return (fixed_t)(s_rise_from[cell] + delta * (k * k * (3 * n - 2 * k)) / (n * n * n));
}

// One step of every travelling cell. Nothing is looked at when nothing travels.
static void rise_update(void)
{
    int i = 0;

    while (i < s_moving_n)
    {
        int cell = s_moving[i];

        if (s_step - s_rise_t0[cell] >= (unsigned long)s_rise_len[cell])
        {
            rise_finish(cell);      // swaps the last travelling cell into slot i: look at i again
            continue;
        }
        s_floor[cell] = rise_height(cell);
        sector_apply(cell);
        i++;
    }
}

// Live clock: engine steps from the wall clock, whatever the rate of the loop.
static void rise_clock_live(void)
{
    unsigned now = (unsigned)I_GetTimeMS();

    s_clock_frac += (now - s_clock_ms) * POV_STEPS_PER_SEC;
    s_clock_ms = now;
    s_step += s_clock_frac / 1000;
    s_clock_frac %= 1000;
}

// -pov-rise <ms>: whole milliseconds 0..POV_RISE_MAX_MS, else the program stops.
static void rise_from_command_line(void)
{
    int i = M_CheckParmWithArgs("-pov-rise", 1);
    int ms = POV_RISE_DEFAULT_MS;

    if (i > 0)
    {
        const char *text = myargv[i + 1];
        char *end = NULL;
        long value;

        errno = 0;
        value = strtol(text, &end, 10);
        if (errno != 0 || end == text || *end != '\0' || !isdigit((unsigned char)text[0]) || value > POV_RISE_MAX_MS)
        {
            I_Error("pov-control: -pov-rise needs whole milliseconds 0..%d, got '%s'", POV_RISE_MAX_MS, text);
        }
        ms = (int)value;
    }
    s_rise_steps = ms == 0 ? 0 : (ms * POV_STEPS_PER_SEC + 500) / 1000;
    if (ms > 0 && s_rise_steps < 1)
    {
        s_rise_steps = 1;
    }
}

// -pov-hole-edge <depth>: a whole number of units, 0..POV_EDGE_MAX, else the program stops. 0 is off.
static void hole_edge_from_command_line(void)
{
    int i = M_CheckParmWithArgs("-pov-hole-edge", 1);
    long depth;
    char *end = NULL;
    const char *text;

    if (i <= 0)
    {
        return;
    }
    text = myargv[i + 1];
    errno = 0;
    depth = strtol(text, &end, 10);
    if (errno != 0 || end == text || *end != '\0' || !isdigit((unsigned char)text[0]) || depth > POV_EDGE_MAX)
    {
        I_Error("pov-control: -pov-hole-edge needs a whole number of units 0..%d, got '%s'", POV_EDGE_MAX, text);
    }
    s_edge_depth = (int)depth;
}

static fixed_t to_fixed_world(double cells)
{
    return (fixed_t)floor((POV_ORIGIN + cells * POV_CELL_SIZE) * 65536.0 + 0.5);
}

static angle_t to_bam(double degrees)
{
    double a = fmod(degrees, 360.0);
    double bam;

    if (a < 0.0)
    {
        a += 360.0;
    }
    if (a >= 360.0)
    {
        a = 0.0;
    }
    bam = a / 360.0 * 4294967296.0;
    if (bam >= 4294967296.0)
    {
        bam = 0.0;
    }
    return (angle_t)bam;
}

static void thing_unlink(pov_thing_t *t)
{
    if (t->linked)
    {
        P_UnsetThingPosition(&t->mo);
        t->linked = 0;
    }
}

// The air of a flier at `step`: it rises while the position changed less than POV_FLY_HOLD_STEPS ago, else it sinks.
static int thing_air(const pov_thing_t *t, unsigned long step)
{
    unsigned long flip = t->moved_step + POV_FLY_HOLD_STEPS;
    unsigned long from = t->air_step;
    long          air = t->air;

    if (from < flip)
    {
        unsigned long to = step < flip ? step : flip;

        air += (long)(to - from);
        from = to;
        if (air > POV_AIR_STEPS)
        {
            air = POV_AIR_STEPS;
        }
    }
    if (step > from)
    {
        air -= (long)(step - from);
        if (air < 0)
        {
            air = 0;
        }
    }
    return (int)air;
}

// A shot (line `shot`): where the flash is and the trace goes, from when it is seen. Fixed for its life of a few steps.
typedef struct
{
    int           used;
    int           flash;                // the muzzle flash is shown (a marauder's)
    unsigned long start;                // the step of its first picture
    fixed_t       fx, fy, fz;           // the muzzle
    fixed_t       ex, ey;               // the end of the trace (the first wall or POV_TRACE_RANGE)
    int           pieces;               // 0: no trace
} shot_t;

static shot_t s_shots[POV_MAX_SHOTS];
static int s_shot_next = 0;
static unsigned s_shots_shown = 0;      // the signature of the shots at the last drawn picture (live mode)

// The step of the next picture: blocking mode draws a picture after every `next` and counts the step in it; live mode counts on.
static unsigned long fight_now(void)
{
    return s_live ? s_step : s_step + 1;
}

// Whether the theme has the small sprites of a shot (`PUFF` A, B, C).
static int fight_art(void)
{
    return POV_FIGHT_ON && s_theme_on && sprites[SPR_PUFF].numframes >= 3;
}

// What of a shot is seen at `step`: bit 0..1 the flash picture + 1 (0 none), bit 2 the trace.
static unsigned shot_stage(const shot_t *sh, unsigned long step)
{
    unsigned long age = step - sh->start;
    unsigned stage = 0;

    if (!sh->used || step < sh->start)
    {
        return 0;
    }
    if (sh->flash && age < 2 * POV_FLASH_FRAME)
    {
        stage = 1 + (unsigned)(age / POV_FLASH_FRAME);
    }
    if (sh->pieces > 0 && age < POV_TRACE_STEPS)
    {
        stage |= 4;
    }
    return stage;
}

static unsigned shots_signature(unsigned long step)
{
    unsigned sig = 0;
    int i;

    for (i = 0; i < POV_MAX_SHOTS; i++)
    {
        sig = sig * 8u + shot_stage(&s_shots[i], step);
    }
    return sig;
}

// A shot of thing `id` along `degrees`: the trace runs at the height of the gun to the first point whose floor is higher
// than that (a wall, a tower, a cell) or POV_TRACE_RANGE. The muzzle and the trace are fixed for the life of the shot.
static void shot_make(const pov_thing_t *t, double degrees, int flash, int fwd, int height)
{
    shot_t *sh = &s_shots[s_shot_next];
    const double rad = fmod(degrees, 360.0) * 3.14159265358979323846 / 180.0;
    const double cx = cos(rad), cy = sin(rad);
    fixed_t z, x, y, lastx, lasty;
    int d;

    s_shot_next = (s_shot_next + 1) % POV_MAX_SHOTS;
    memset(sh, 0, sizeof(*sh));
    z = body_floor(R_PointInSubsector(t->mo.x, t->mo.y)->sector) + height * FRACUNIT;
    sh->used = 1;
    sh->flash = flash;
    sh->start = fight_now();
    sh->fx = lastx = t->mo.x + (fixed_t)floor(cx * fwd * FRACUNIT + 0.5);
    sh->fy = lasty = t->mo.y + (fixed_t)floor(cy * fwd * FRACUNIT + 0.5);
    sh->fz = z;
    for (d = POV_RAY_STEP; d <= POV_TRACE_RANGE; d += POV_RAY_STEP)
    {
        x = sh->fx + (fixed_t)floor(cx * d * FRACUNIT + 0.5);
        y = sh->fy + (fixed_t)floor(cy * d * FRACUNIT + 0.5);
        if (R_PointInSubsector(x, y)->sector->floorheight > z)
        {
            break;
        }
        lastx = x;
        lasty = y;
    }
    sh->ex = lastx;
    sh->ey = lasty;
    if (lastx != sh->fx || lasty != sh->fy)
    {
        const double len = sqrt(((double)(lastx - sh->fx)) * ((double)(lastx - sh->fx))
                                + ((double)(lasty - sh->fy)) * ((double)(lasty - sh->fy))) / FRACUNIT;

        sh->pieces = (int)ceil(len / POV_TRACE_PIECE);
        if (sh->pieces > POV_TRACE_SEGMENTS)
        {
            sh->pieces = POV_TRACE_SEGMENTS;
        }
    }
    s_dirty = 1;
}

// Called by the renderer (r_things.c R_DrawMasked) once a picture: the flash and the pieces of the trace of the shots seen now.
void POV_FightSprites(void)
{
    const unsigned long step = s_step;
    int i, k;

    if (!fight_art())
    {
        return;
    }
    for (i = 0; i < POV_MAX_SHOTS; i++)
    {
        const shot_t *sh = &s_shots[i];
        const unsigned stage = shot_stage(sh, step);

        if (stage & 3)
        {
            R_ProjectFlash(sh->fx, sh->fy, sh->fz, (int)(stage & 3) - 1);
        }
        if (stage & 4)
        {
            for (k = 0; k < sh->pieces; k++)
            {
                const double a = (double)k / sh->pieces, b = (double)(k + 1) / sh->pieces;

                R_ProjectTrace(sh->fx + (fixed_t)((double)(sh->ex - sh->fx) * a), sh->fy + (fixed_t)((double)(sh->ey - sh->fy) * a), sh->fz,
                               sh->fx + (fixed_t)((double)(sh->ex - sh->fx) * b), sh->fy + (fixed_t)((double)(sh->ey - sh->fy) * b), sh->fz, 2);
            }
        }
    }
}

// Puts the overlay of the shots on the picture (after the outline pass) and clears it.
static void overlay_apply(void)
{
    int i;

    for (i = 0; i < pov_over_n; i++)
    {
        const int p = pov_over_list[i];

        if (pov_over[p] != 0)
        {
            I_VideoBuffer[p] = (unsigned char)(pov_over[p] - 1);
            pov_over[p] = 0;
        }
    }
    pov_over_n = 0;
}

// ---------------------------------------------------------------------------------------
// The HUD (COSMERGON.md, "HUD"): the texts the bridge sets (`hud where|do|say|on <text>`) are laid on the finished true-colour picture
// (DG_ScreenBuffer, after the palette; POV_ControlHudOverlay, called from I_FinishUpdate) in JetBrains Mono on a translucent panel,
// so that they look the same in every theme. The font is the tables of pov_hud_font.h (tools/make_hud_font.py), no font file is read.
// ---------------------------------------------------------------------------------------
#include "pov_hud_font.h"

typedef struct
{
    unsigned int cp[POV_HUD_CHARS];     // code points
    int          n;                     // 0: the element is not set
} hud_text_t;

enum { HUD_DO = 0, HUD_ON = 1, HUD_WHERE = 2, HUD_SAY = 3, HUD_SLOTS = 4 };
static hud_text_t s_hud_text[HUD_SLOTS];
static unsigned long s_hud_say_until = 0;       // `say` is shown while the clock is before this
static int s_hud_say_drawn = 0;                 // the last picture showed the say (live: it is due a picture when it ends)
static int s_hud_say_show = 0;                  // the picture being finished shows the say instead of the mission
static int s_hud_hidden = 0;                    // key H
static int s_hud_rows = 12;                     // rows of the terminal field: the line height is the picture height / this
static unsigned int s_hud_fg = 0xc0c8f4, s_hud_bg = 0x1b1b27;

static void hud_set(int slot, const hud_text_t *text)
{
    s_hud_text[slot] = *text;
    if (slot == HUD_SAY)
    {
        s_hud_say_until = s_step + POV_HUD_SAY_STEPS;
    }
    s_dirty = 1;
}

void POV_ControlToggleHud(void)
{
    if (POV_HUD_ON)
    {
        s_hud_hidden = !s_hud_hidden;
        s_dirty = 1;
    }
}

// Called in the render, before the picture is finished: what the overlay will show, and whether a say is due to end (live).
static void hud_prepare(void)
{
    s_hud_say_show = POV_HUD_ON && !s_hud_hidden && s_hud_text[HUD_SAY].n > 0 && s_step < s_hud_say_until;
    s_hud_say_drawn = s_hud_say_show;
}

// The glyph index of a code point in the tables, or -1 (a gap).
static int hud_glyph(unsigned int cp)
{
    if (cp >= 0x20 && cp <= 0x7E)
    {
        return (int)cp - 0x20;
    }
    return cp == 0xB7 ? 95 : cp == 0x2014 ? 96 : -1;
}

static unsigned int hud_mix(unsigned int under, unsigned int over, unsigned int num, unsigned int den)
{
    unsigned int shift, out = 0;

    for (shift = 0; shift <= 16; shift += 8)
    {
        const unsigned int u = (under >> shift) & 0xFF, o = (over >> shift) & 0xFF;

        out |= ((u * (den - num) + o * num + den / 2) / den) << shift;
    }
    return out;
}

// One text on a panel flush in a corner: top = 1 is the top right corner, else the bottom right one. `buf` is w x h, 0x00RRGGBB.
static void hud_panel(uint32_t *buf, int w, int h, const hud_text_t *t, int top)
{
    const int line = h / s_hud_rows;
    const pov_hud_font_t *font = &pov_hud_fonts[0];
    int k, pad, panel_w, panel_h, x0, y0, tx, ty, i;

    for (k = 0; k < POV_HUD_FONTS; k++)
    {
        if (pov_hud_fonts[k].cell_h <= line)
        {
            font = &pov_hud_fonts[k];
        }
    }
    panel_h = line > font->cell_h ? line : font->cell_h;
    pad = (3 * line + 5) / 10;
    panel_w = t->n * font->cell_w + 2 * pad;
    x0 = w - panel_w;
    y0 = top ? 0 : h - panel_h;
    for (ty = y0 < 0 ? 0 : y0; ty < y0 + panel_h && ty < h; ty++)
    {
        for (tx = x0 < 0 ? 0 : x0; tx < w; tx++)
        {
            buf[(size_t)ty * w + tx] = hud_mix(buf[(size_t)ty * w + tx], s_hud_bg, POV_HUD_PANEL_PERCENT, 100);
        }
    }
    for (i = 0; i < t->n; i++)
    {
        const int g = hud_glyph(t->cp[i]);
        const unsigned char *p, *end;
        int cell = 0;

        if (g < 0)
        {
            continue;
        }
        p = font->data + font->at[g];
        end = font->data + font->at[g + 1];
        while (p < end)
        {
            int run = 1, a = *p++;

            if (a == 0)
            {
                run = *p++;
            }
            for (; run > 0; run--, cell++)
            {
                const int gx = x0 + pad + i * font->cell_w + cell % font->cell_w;
                const int gy = y0 + (panel_h - font->cell_h) / 2 + cell / font->cell_w;

                if (a != 0 && gx >= 0 && gx < w && gy >= 0 && gy < h)
                {
                    uint32_t *px = &buf[(size_t)gy * w + gx];

                    *px = hud_mix(*px, s_hud_fg, (unsigned int)a, 255);
                }
            }
        }
    }
}

// The HUD on the finished picture (w x h output points, 0x00RRGGBB): `where` top right, the mission (`say` for 6 s, else `do`) bottom right.
void POV_ControlHudOverlay(uint32_t *buf, int w, int h)
{
    const hud_text_t *mission = s_hud_say_show ? &s_hud_text[HUD_SAY] : &s_hud_text[HUD_DO];

    if (!POV_HUD_ON || s_hud_hidden)
    {
        return;
    }
    if (s_hud_text[HUD_WHERE].n > 0)
    {
        hud_panel(buf, w, h, &s_hud_text[HUD_WHERE], 1);
    }
    if (mission->n > 0)
    {
        hud_panel(buf, w, h, mission, 0);
    }
}

// The first look of the dying pictures of a kind that has them (the marauder and the monster), else -1.
static int die_base(int kind)
{
    return kind == KIND_MARAUDER ? LOOK_DIE0 : kind == KIND_MONSTER ? LOOK_M_DIE0 : -1;
}

// Whether the theme's strip of a kind has its four dying pictures.
static int die_has(int kind)
{
    const int need = kind == KIND_MARAUDER ? MARAUDER_DIE_LOOKS : kind == KIND_MONSTER ? MONSTER_LOOKS : -1;

    return need > 0 && s_theme_on && sprites[s_thing_kind[kind].sprite].numframes >= need;
}

// The look (die_base(), the four) of a dying or rising marauder or monster at `step`, or -1 when none runs (no animation, finished, or a theme without the four pictures).
static int die_look(const pov_thing_t *t, unsigned long step)
{
    long n;

    if (!POV_FIGHT_ON || t->die_dir == 0 || !die_has(t->die_kind))
    {
        return -1;
    }
    n = (long)step > t->die_t0 ? ((long)step - t->die_t0) / POV_DIE_STEPS : 0;
    if (n >= DIE_LOOKS)
    {
        return -1;
    }
    return die_base(t->die_kind) + (t->die_dir > 0 ? (int)n : DIE_LOOKS - 1 - (int)n);
}

// The frame of a kind's sprite and the height over its floor that a thing shows at `step`. A flier perched is on the floor;
// in the air it beats its wings, floats at its lift and swings up and down by a few units; landing and take-off are eased.
static void thing_look(const pov_thing_t *t, unsigned long step, int *look, int *lift)
{
    const int kind = t->kind;

    *look = 0;
    *lift = s_thing_kind[kind].lift;
    if (die_look(t, step) >= 0)
    {
        *look = die_look(t, step);
        *lift = s_thing_kind[t->die_kind].lift;
    }
    else if (s_thing_kind[kind].motion == MOTION_FLIER)
    {
        const int air = thing_air(t, step);
        const double k = (double)air / POV_AIR_STEPS;
        const double ease = k * k * (3.0 - 2.0 * k);
        static const unsigned char beat[POV_BEAT_STEPS] = { LOOK_GLIDE, LOOK_GLIDE, LOOK_UP, LOOK_UP, LOOK_UP,
                                                            LOOK_GLIDE, LOOK_GLIDE, LOOK_DOWN, LOOK_DOWN, LOOK_DOWN };
        // the swing is sampled where the wings change their look, so that a flier needs a new picture at those steps only
        static const unsigned char beat_from[POV_BEAT_STEPS] = { 0, 0, 2, 2, 2, 5, 5, 7, 7, 7 };
        const unsigned phase = (unsigned)((step + t->seed * 3u) % POV_BEAT_STEPS);
        const unsigned long sampled = step - (phase - beat_from[phase]);
        const double swing = sin(6.283185307179586 * (double)((sampled + t->seed * 17u) % POV_BOB_STEPS) / POV_BOB_STEPS);

        *lift = (int)floor(s_thing_kind[kind].lift * ease + POV_BOB_UNITS * swing * ease + 0.5);
        if (s_theme_on && sprites[s_thing_kind[kind].sprite].numframes >= LOOKS)
        {
            *look = air == 0 ? LOOK_PERCHED : beat[phase];
        }
        if (POV_FIGHT_ON && s_theme_on && t->pose == POSE_SHOT && step < t->pose_until && sprites[s_thing_kind[kind].sprite].numframes >= BIRD_LOOKS)
        {
            *look = LOOK_ATTACK;
        }
    }
    else if (s_thing_kind[kind].motion == MOTION_WALKER && s_theme_on && POV_FIGHT_ON && kind == KIND_MONSTER
             && sprites[s_thing_kind[kind].sprite].numframes >= MONSTER_LOOKS)
    {
        // the monster: no fall look, no hit look (a `hit` leaves it walking or standing); its attack runs through three pictures
        if (step < t->pose_until && t->pose == POSE_SHOT)
        {
            const long left = (long)(t->pose_until - step);      // POV_FIRE_STEPS .. 1
            const long done = left > POV_FIRE_STEPS ? 0 : POV_FIRE_STEPS - left;

            *look = LOOK_M_ATTACK0 + (int)(done * M_ATTACK_LOOKS / POV_FIRE_STEPS);
        }
        else if (step - t->moved_step < POV_WALK_HOLD_STEPS)
        {
            *look = LOOK_WALK0 + (int)(((step + t->seed * 3u) / POV_MONSTER_BEAT_STEPS) % MONSTER_WALK_LOOKS);
        }
    }
    else if ((POV_FIGHT_ON || POV_FALL_ON) && s_theme_on && s_thing_kind[kind].motion == MOTION_WALKER && kind != KIND_MONSTER
             && sprites[s_thing_kind[kind].sprite].numframes >= MARAUDER_LOOKS)
    {
        if (POV_FALL_ON && step < t->fall_until)
        {
            *look = LOOK_FALL;
        }
        else if (POV_FIGHT_ON && step < t->pose_until && t->pose != POSE_NONE)
        {
            *look = t->pose == POSE_SHOT ? LOOK_FIRE : LOOK_HIT;
        }
        else if (POV_FIGHT_ON && step - t->moved_step < POV_WALK_HOLD_STEPS)
        {
            *look = LOOK_WALK0 + (int)(((step + t->seed * 3u) / POV_WALK_BEAT_STEPS) % WALK_LOOKS);
        }
    }
}

static void thing_place(int id, int kind, fixed_t x, fixed_t y, angle_t angle, int z)
{
    pov_thing_t *t = &s_things[id];
    const fixed_t zt = (fixed_t)z * FRACUNIT;
    int die_dir = t->used && t->kind == kind ? t->die_dir : 0;    // an animation runs on while lines of the same kind come
    long die_t0 = t->die_t0;
    angle_t die_angle = t->die_angle;
    int die_kind = t->die_kind;
    const int dier = t->kind == KIND_CORPSE ? kind : t->kind;      // the kind that falls (it was this) or rises (it is this now)

    if (POV_FIGHT_ON && t->used && (t->kind == KIND_CORPSE) != (kind == KIND_CORPSE) && die_has(dier))
    {
        // a marauder or monster falls (the same id is a corpse now) or a corpse rises: the four pictures, from where a running one stands in them
        const int now_look = die_kind == dier ? die_look(t, fight_now()) : -1;
        int done = 0;      // pictures of the new direction that are already behind it

        die_dir = kind == KIND_CORPSE ? 1 : -1;
        die_kind = dier;
        if (now_look >= 0)
        {
            done = die_dir > 0 ? now_look - die_base(dier) : die_base(dier) + DIE_LOOKS - 1 - now_look;
        }
        die_t0 = (long)fight_now() - (long)done * POV_DIE_STEPS;
        die_angle = t->mo.angle;
    }
    if (!t->used || t->kind != kind)
    {
        // seen for the first time: a flier is taken to be in flight (it entered the window moving), a walker to stand
        t->moved_step = s_thing_kind[kind].motion == MOTION_WALKER ? s_step - POV_WALK_HOLD_STEPS : s_step;
        t->air = POV_AIR_STEPS;
        t->air_step = s_step;
        t->pose = POSE_NONE;
        t->pose_until = 0;
        t->z_from = t->z_to = zt;           // seen for the first time: it is where it says, no glide
        t->z_t0 = s_step;
        t->fall_until = 0;
    }
    else
    {
        if (POV_FALL_ON && zt != t->z_to)
        {
            t->z_from = z_glide(t->z_from, t->z_to, t->z_t0, s_step);
            t->z_to = zt;
            t->z_t0 = s_step;
            if (zt < t->z_from)
            {
                t->fall_until = fight_now() + POV_FALL_LOOK_STEPS;   // lower than before: it falls
            }
        }
        t->air = thing_air(t, s_step);
        t->air_step = s_step;
        if (x != t->moved_x || y != t->moved_y)
        {
            t->moved_step = s_step;
        }
    }
    if (!t->used)
    {
        t->fly_len = 0;                     // `gone` ended a flight; a new line for a thing in flight only moves its end
    }
    t->moved_x = x;
    t->moved_y = y;
    t->seed = (unsigned)id;
    t->shown_look = -1;
    thing_unlink(t);
    memset(&t->mo, 0, sizeof(t->mo));
    t->mo.x = x;
    t->mo.y = y;
    t->mo.angle = die_dir > 0 ? die_angle : angle;      // it falls the way it faced
    t->die_dir = die_dir;
    t->die_kind = die_kind;
    t->die_t0 = die_t0;
    t->die_angle = die_angle;
    t->kind = kind;
    t->mo.sprite = s_thing_kind[kind].sprite;
    t->mo.frame = s_thing_kind[kind].frame;
    t->mo.flags = MF_NOBLOCKMAP;     // only the sector list: the renderer finds it there
    P_SetThingPosition(&t->mo);
    t->linked = 1;
    t->used = 1;
    s_dirty = 1;
}

static void camera_place(fixed_t x, fixed_t y, angle_t angle, int z)
{
    mobj_t *mo = players[consoleplayer].mo;
    const fixed_t zt = (fixed_t)z * FRACUNIT;

    if (POV_FALL_ON && (zt != s_cam_to || s_cam_hold))
    {
        // a new level shown (s_cam_hold): the height stands at once; else the camera glides from where it is
        s_cam_from = s_cam_hold ? zt : z_glide(s_cam_from, s_cam_to, s_cam_t0, s_step);
        s_cam_to = zt;
        s_cam_t0 = s_step;
    }
    s_cam_hold = 0;

    P_UnsetThingPosition(mo);
    mo->x = x;
    mo->y = y;
    mo->angle = angle;
    P_SetThingPosition(mo);
    s_dirty = 1;
}

// Whether a thing would look different now (live mode: a perched flier and a still world cost nothing).
static int things_changed(void)
{
    int i;

    for (i = 0; i < POVC_MAX_THINGS; i++)
    {
        const pov_thing_t *t = &s_things[i];
        int look, lift;

        if (t->used && t->fly_len != 0)
        {
            return 1;
        }
        if (t->used && t->die_dir != 0)
        {
            thing_look(t, s_step, &look, &lift);
            if (look != t->shown_look)
            {
                return 1;
            }
        }
        if (t->used && POV_FALL_ON)
        {
            thing_look(t, s_step, &look, &lift);
            if (look != t->shown_look || z_glide(t->z_from, t->z_to, t->z_t0, s_step) != t->shown_z)
            {
                return 1;
            }
        }
        if (t->used && s_thing_kind[t->kind].motion != MOTION_NONE && (POV_FIGHT_ON || s_thing_kind[t->kind].motion == MOTION_FLIER))
        {
            thing_look(t, s_step, &look, &lift);
            if (look != t->shown_look || lift != t->shown_lift)
            {
                return 1;
            }
        }
        else if (t->used && POV_FIGHT_ON && t->pose != POSE_NONE)
        {
            thing_look(t, s_step, &look, &lift);
            if (look != t->shown_look)
            {
                return 1;
            }
        }
    }
    if (POV_FALL_ON && z_glide(s_cam_from, s_cam_to, s_cam_t0, s_step) != s_cam_shown)
    {
        return 1;
    }
    return shots_signature(s_step) != s_shots_shown;
}

// A ride: while the camera stands in a shaft and its line has a height (`cam` z), the floor of the shaft's two cells lies at
// its feet in every picture, the body stands on it and rides with it (cos20 #1257). Only the sectors are set; s_floor keeps
// what the `shaft` line said, and the floor is there again when the camera leaves the shaft or stands.
static int s_platform[2] = { -1, -1 };

static int platform_set(const sector_t *under)
{
    const int cell = (int)(under - sectors);
    fixed_t floor;
    int i;

    for (i = 0; i < 2; i++)
    {
        if (s_platform[i] >= 0)
        {
            sector_apply(s_platform[i]);
            s_platform[i] = -1;
        }
    }
    if (!POV_FALL_ON || s_cam_shown == 0 || !is_shaft(s_kind_of[cell]))
    {
        return 0;
    }
    s_platform[0] = cell;
    for (i = 0; i < 4; i++)
    {
        const int other = neighbour(cell, i);

        if (other >= 0 && is_shaft(s_kind_of[other]) && s_kind_of[other] != s_kind_of[cell])
        {
            s_platform[1] = other;
        }
    }
    floor = s_floor[cell] + s_cam_shown;
    if (floor > POV_LIFT_MAX * FRACUNIT)
    {
        floor = POV_LIFT_MAX * FRACUNIT;        // the ceiling of a shaft stays over its floor
    }
    for (i = 0; i < 2; i++)
    {
        if (s_platform[i] >= 0)
        {
            sectors[s_platform[i]].floorheight = floor;
        }
    }
    return 1;
}

#define POV_THROW_HAND 44     // units over the floor where a flight starts
#define POV_THROW_ARC  64     // units the middle of the flight lies over the straight line
#define POV_THROW_NEAR 96     // units: nearer to the camera than this it is not drawn (the thrower's own view: it starts in the eye)

// The length of (dx, dy). Not hypot(): it asks for glibc 2.35, and the built program shall run from 2.34 on.
static double flat_length(double dx, double dy)
{
    return sqrt(dx * dx + dy * dy);
}

static void thing_move(pov_thing_t *t, fixed_t x, fixed_t y)
{
    P_UnsetThingPosition(&t->mo);
    t->mo.x = x;
    t->mo.y = y;
    P_SetThingPosition(&t->mo);
}

// A thing in flight (`throw`): commit() has put it where it will lie, z and all; this takes it back along the way. When the
// time is over it stays there.
static void throw_apply(pov_thing_t *t)
{
    const long age = (long)(s_step - t->fly_t0);
    const double k = age < 0 ? 0.0 : (double)age / (double)t->fly_len;

    if (k >= 1.0)
    {
        t->fly_len = 0;
        return;
    }
    thing_move(t, t->fly_x + (fixed_t)(((double)t->moved_x - t->fly_x) * k), t->fly_y + (fixed_t)(((double)t->moved_y - t->fly_y) * k));
    t->mo.z = t->fly_z + (fixed_t)(((double)t->mo.z - t->fly_z) * k + 4.0 * POV_THROW_ARC * FRACUNIT * k * (1.0 - k));
    {
        const mobj_t *cam = players[consoleplayer].mo;

        t->mo.pov_sub = flat_length((t->mo.x - cam->x) / 65536.0, (t->mo.y - cam->y) / 65536.0) < POV_THROW_NEAR ? 2 : 0;
    }
}

// Floors may have changed since a thing was placed: z follows the floor of its cell; the eye
// follows the floor of the cell the camera stands in.
static void commit(void)
{
    int i, rides;
    player_t *p = &players[consoleplayer];
    const sector_t *under = p->mo->subsector->sector;

    if (POV_FALL_ON)
    {
        s_cam_shown = z_glide(s_cam_from, s_cam_to, s_cam_t0, s_step);
    }
    rides = platform_set(under);
    for (i = 0; i < POVC_MAX_THINGS; i++)
    {
        pov_thing_t *t = &s_things[i];

        if (t->used)
        {
            int look, lift;

            if (t->fly_len != 0)
            {
                thing_move(t, t->moved_x, t->moved_y);
            }
            thing_look(t, s_step, &look, &lift);
            t->shown_look = look;
            t->shown_lift = lift;
            t->mo.frame = s_thing_kind[t->kind].frame + look;
            if (t->die_dir != 0)
            {
                // a falling marauder or monster is still drawn with its own sprite; when its pictures are over, the corpse (or it) stands
                t->mo.sprite = look >= die_base(t->die_kind) && die_look(t, s_step) >= 0 ? s_thing_kind[t->die_kind].sprite : s_thing_kind[t->kind].sprite;
                if (die_look(t, s_step) < 0)
                {
                    t->die_dir = 0;
                }
            }
            t->mo.z = body_floor(t->mo.subsector->sector) + lift * FRACUNIT;
            if (POV_FALL_ON)
            {
                const fixed_t above = lift * FRACUNIT + z_glide(t->z_from, t->z_to, t->z_t0, s_step);

                t->shown_z = z_glide(t->z_from, t->z_to, t->z_t0, s_step);
                t->mo.z += t->shown_z;
                // the feet under the floor: in a hole the thing is drawn under the rim's line of sight, elsewhere the floor hides it
                t->mo.pov_sub = above >= 0 ? 0 : s_kind_of[t->mo.subsector->sector - sectors] == K_HOLE ? 1 : 2;
            }
            if (t->fly_len != 0)
            {
                throw_apply(t);
            }
        }
    }
    p->mo->z = rides ? s_floor[under - sectors] : body_floor(under);
    p->viewz = p->mo->z + POV_EYE * FRACUNIT;
    if (POV_FALL_ON)
    {
        p->viewz += s_cam_shown;
        if (!rides && p->viewz < p->mo->z + FRACUNIT)
        {
            p->viewz = p->mo->z + FRACUNIT;     // outside the contract (the eye is over the floor): never under it
        }
    }
    s_shots_shown = shots_signature(s_step);
}

// ---------------------------------------------------------------------------------------
// Parser: one line -> one validated command. Nothing is applied before the whole line is valid.
// ---------------------------------------------------------------------------------------
#define POVC_MAX_CLOCK 4102444800.0       // the year 2100
typedef enum { OP_CELL, OP_ROW, OP_THING, OP_GONE, OP_SHOT, OP_HIT, OP_CAM, OP_LIGHT, OP_NEXT, OP_SIZE, OP_ORIGIN, OP_DAYTIME, OP_CLOCK, OP_PLACE, OP_SHADOWS, OP_CLOUDS, OP_WORLD, OP_CUBE, OP_NOCUBE, OP_SHAFT, OP_BELOW_ROW, OP_BELOW_CELL, OP_BELOW_THING, OP_BELOW_GONE, OP_BELOW_CLEAR, OP_HUD, OP_HUD_ROWS, OP_HUD_COLOURS, OP_PLAGUE, OP_FLARE, OP_COMET, OP_BLAST, OP_THROW, OP_QUIT } op_t;

typedef struct
{
    op_t   op;
    int    a, b;                       // cell x/y, row y, id, light, next n
    int    kind;
    int    lvl;                        // below: the level, 1..POVC_BELOW_MAX
    int    z;                          // cam, thing: the height of the feet over the floor (units, "Falling")
    int    w[4];                       // world: cube x, y, z, level; cube: x, y, z, dim
    double x, y, angle;
    unsigned char row[POVC_GRID];
    unsigned int cp[POV_HUD_CHARS];     // hud: the text as code points, cut to POV_HUD_CHARS
    int    cm[7];                       // comet: x0 y0 z0 x1 y1 z1 ms (ms 0: `end`)
    char   name[24];                    // comet: the id
    int    ncp;
} command_t;

static int parse_double(const char *tok, double *out)
{
    size_t len = strlen(tok);
    size_t i;
    char *end = NULL;
    double v;

    if (len == 0 || len > 24)
    {
        return 0;
    }
    for (i = 0; i < len; i++)
    {
        if (strchr("0123456789+-.eE", tok[i]) == NULL)
        {
            return 0;
        }
    }
    errno = 0;
    v = strtod(tok, &end);
    if (end != tok + len || errno != 0 || !isfinite(v))
    {
        return 0;
    }
    *out = v;
    return 1;
}

static int parse_int(const char *tok, long lo, long hi, int *out)
{
    size_t len = strlen(tok);
    size_t i;
    char *end = NULL;
    long v;

    if (len == 0 || len > 9)
    {
        return 0;
    }
    for (i = 0; i < len; i++)
    {
        if (!isdigit((unsigned char)tok[i]) && !(i == 0 && tok[i] == '-' && len > 1))
        {
            return 0;
        }
    }
    errno = 0;
    v = strtol(tok, &end, 10);
    if (end != tok + len || errno != 0 || v < lo || v > hi)
    {
        return 0;
    }
    *out = (int)v;
    return 1;
}

// Cell coordinate: a number, integral, 0..47.
static const char *parse_cell_coord(const char *tok, int *out)
{
    double v;

    if (!parse_double(tok, &v))
    {
        return "bad number";
    }
    if (v != floor(v) || v < 0.0 || v > (double)(POVC_GRID - 1))
    {
        return "cell coordinate must be an integer 0..47";
    }
    *out = (int)v;
    return NULL;
}

// Position in cells: 0 <= v < 48.
static const char *parse_pos(const char *tok, double *out)
{
    double v;

    if (!parse_double(tok, &v))
    {
        return "bad number";
    }
    if (v < 0.0 || v >= (double)POVC_GRID)
    {
        return "position out of range 0..<48";
    }
    *out = v;
    return NULL;
}

static const char *parse_angle(const char *tok, double *out)
{
    double v;

    if (!parse_double(tok, &v))
    {
        return "bad number";
    }
    if (fabs(v) > 1000000.0)
    {
        return "angle out of range";
    }
    *out = v;
    return NULL;
}

static int kind_from_char(char c)
{
    switch (c)
    {
    case '.': return K_EMPTY;
    case '#': return K_CELL;
    case '=': return K_WALL;
    case 'T': return K_TOWER;
    case 'O': return K_OWN;
    case 'R': return K_RING;
    case 'K': return K_ALCOVE;
    case 'P': return K_SHAFT_LO;
    case 'Q': return K_SHAFT_HI;
    case 'H': return K_HOLE;
    case 'r': return K_RUBBLE;
    case 'u': return K_TOWER_DOWN;
    case 'D': return K_DOOR;
    case 'd': return K_DOOR_OPEN;
    default: return -1;
    }
}

// `world <cube_x> <cube_y> <cube_z> <level> <dim>`: where the field lies in the world (COSMERGON.md, "The sky").
static const char *parse_world(char **tok, int ntok, command_t *c)
{
    int i;

    if (ntok != 6)
    {
        return "world needs <cube_x> <cube_y> <cube_z> <level> <dim>";
    }
    c->op = OP_WORLD;
    for (i = 0; i < 3; i++)
    {
        if (!parse_int(tok[1 + i], -POVC_MAX_CUBE_POS, POVC_MAX_CUBE_POS, &c->w[i]))
        {
            return "a cube position must be an integer within +-10,000";
        }
    }
    if (!parse_int(tok[5], POVC_DIM_MIN, POVC_DIM_MAX, &c->b))
    {
        return "dim must be an integer 8..1024 (cells a side of the cube)";
    }
    if (!parse_int(tok[4], 0, c->b - 1, &c->w[3]))
    {
        return "level must be an integer 0..dim-1";
    }
    return NULL;
}

// `cube <id> <cube_x> <cube_y> <cube_z> <dim>`: a neighbour cube at its grid position.
static const char *parse_cube(char **tok, int ntok, command_t *c)
{
    int i;

    if (ntok != 6)
    {
        return "cube needs <id> <cube_x> <cube_y> <cube_z> <dim>";
    }
    c->op = OP_CUBE;
    if (!parse_int(tok[1], 0, POVC_MAX_CUBES - 1, &c->a))
    {
        return "id must be an integer 0..63";
    }
    for (i = 0; i < 3; i++)
    {
        if (!parse_int(tok[2 + i], -POVC_MAX_CUBE_POS, POVC_MAX_CUBE_POS, &c->w[i]))
        {
            return "a cube position must be an integer within +-10,000";
        }
    }
    return parse_int(tok[5], POVC_DIM_MIN, POVC_DIM_MAX, &c->w[3]) ? NULL : "dim must be an integer 8..1024";
}

// Returns NULL when the line is a valid command (stored in *c) or the reason it is not.
static int kind_from_name(const char *name)
{
    int k;

    for (k = 0; k < K_COUNT; k++)
    {
        if (strcmp(name, s_kind[k].name) == 0)
        {
            return k;
        }
    }
    return -1;
}

// `below <k> row <y> <48 characters>`, `below <k> cell <x> <y> <kind>`, `below <k> thing <id> <kind> <x> <y> <angle>`,
// `below <k> gone <id>`, `below <k> clear` (COSMERGON.md, "Holes and the levels below"); tok[0] is "below".
static const char *parse_below(char **tok, int ntok, command_t *c)
{
    const char *err;
    int i;

    if (ntok < 3)
    {
        return "below needs <k> and a line";
    }
    if (!parse_int(tok[1], 1, POVC_BELOW_MAX, &c->lvl))
    {
        return "the level of below must be an integer 1..16";
    }
    if (strcmp(tok[2], "clear") == 0)
    {
        c->op = OP_BELOW_CLEAR;
        return ntok == 3 ? NULL : "below clear takes no more";
    }
    if (strcmp(tok[2], "row") == 0)
    {
        if (ntok != 5)
        {
            return "below row needs <k> <y> <48 characters>";
        }
        c->op = OP_BELOW_ROW;
        if ((err = parse_cell_coord(tok[3], &c->a)) != NULL)
        {
            return err;
        }
        if (strlen(tok[4]) != POVC_GRID)
        {
            return "row needs exactly 48 characters";
        }
        for (i = 0; i < POVC_GRID; i++)
        {
            int k = kind_from_char(tok[4][i]);

            if (k < 0)
            {
                return "bad character in row (use . # = T O R K P Q H)";
            }
            c->row[i] = (unsigned char)k;
        }
        return NULL;
    }
    if (strcmp(tok[2], "cell") == 0)
    {
        if (ntok != 6)
        {
            return "below cell needs <k> <x> <y> <kind>";
        }
        c->op = OP_BELOW_CELL;
        if ((err = parse_cell_coord(tok[3], &c->a)) != NULL || (err = parse_cell_coord(tok[4], &c->b)) != NULL)
        {
            return err;
        }
        c->kind = kind_from_name(tok[5]);
        return c->kind < 0 ? "unknown kind" : NULL;
    }
    if (strcmp(tok[2], "thing") == 0)
    {
        if (ntok != 8)
        {
            return "below thing needs <k> <id> <kind> <x> <y> <angle>";
        }
        c->op = OP_BELOW_THING;
        if (!parse_int(tok[3], 0, POVC_MAX_THINGS - 1, &c->a))
        {
            return "id must be an integer 0..255";
        }
        c->kind = -1;
        for (i = 0; i < THING_KINDS; i++)
        {
            if (strcmp(tok[4], s_thing_kind[i].name) == 0)
            {
                c->kind = i;
            }
        }
        if (c->kind < 0)
        {
            return "unknown kind";
        }
        if ((err = parse_pos(tok[5], &c->x)) != NULL || (err = parse_pos(tok[6], &c->y)) != NULL
            || (err = parse_angle(tok[7], &c->angle)) != NULL)
        {
            return err;
        }
        return NULL;
    }
    if (strcmp(tok[2], "gone") == 0)
    {
        if (ntok != 4)
        {
            return "below gone needs <k> <id>";
        }
        c->op = OP_BELOW_GONE;
        return parse_int(tok[3], 0, POVC_MAX_THINGS - 1, &c->a) ? NULL : "id must be an integer 0..255";
    }
    return "below needs row, cell, thing, gone or clear";
}

static const char *parse_line(const unsigned char *line, size_t len, command_t *c)
{
    char buf[POVC_MAX_LINE + 1];
    char *tok[10];
    int ntok = 0;
    size_t i;
    char *p;
    const char *err;
    const int hud_line = POV_HUD_ON && len >= 4 && memcmp(line, "hud ", 4) == 0;

    if (len > 0 && line[len - 1] == '\r')
    {
        len--;
    }
    if (len == 0)
    {
        return "empty line";
    }
    for (i = 0; i < len; i++)
    {
        unsigned char ch = line[i];

        // a `hud` line may carry UTF-8 (checked in its own branch); every other line is printable ASCII
        if (!((ch >= 0x20 && ch <= 0x7E) || ch == '\t' || (ch >= 0x80 && hud_line)))
        {
            return "byte outside printable ASCII";
        }
        buf[i] = (char)ch;
    }
    buf[len] = '\0';

    if (POV_HUD_ON && strncmp(buf, "hud ", 4) == 0)
    {
        static const char *const slots[4] = { "do", "on", "where", "say" };
        char *word = buf + 4;
        char *rest;
        size_t n;
        int k;

        while (*word == ' ')
        {
            word++;
        }
        rest = word;
        while (*rest != '\0' && *rest != ' ')
        {
            rest++;
        }
        n = (size_t)(rest - word);
        while (*rest == ' ')
        {
            rest++;
        }
        memset(c, 0, sizeof(*c));
        if (n == 4 && strncmp(word, "rows", 4) == 0)
        {
            c->op = OP_HUD_ROWS;
            return parse_int(rest, POV_HUD_ROWS_MIN, POV_HUD_ROWS_MAX, &c->a) ? NULL : "hud rows must be an integer 4..200";
        }
        if (n == 7 && strncmp(word, "colours", 7) == 0)
        {
            unsigned int v[2];
            int j, d;

            if (strlen(rest) != 13 || rest[6] != ' ')
            {
                return "hud colours needs two colours, rrggbb rrggbb";
            }
            for (j = 0; j < 2; j++)
            {
                v[j] = 0;
                for (d = 0; d < 6; d++)
                {
                    const char ch = rest[j * 7 + d];
                    const int digit = ch >= '0' && ch <= '9' ? ch - '0' : ch >= 'a' && ch <= 'f' ? ch - 'a' + 10 : ch >= 'A' && ch <= 'F' ? ch - 'A' + 10 : -1;

                    if (digit < 0)
                    {
                        return "hud colours: six hex digits each";
                    }
                    v[j] = v[j] * 16 + (unsigned int)digit;
                }
            }
            c->op = OP_HUD_COLOURS;
            c->a = (int)v[0];
            c->b = (int)v[1];
            return NULL;
        }
        for (k = 0; k < 4; k++)
        {
            if (strlen(slots[k]) == n && strncmp(word, slots[k], n) == 0)
            {
                break;
            }
        }
        if (k == 4)
        {
            return "hud needs where, do, say, on, rows or colours, then the value";
        }
        if (strchr(rest, '\t') != NULL)
        {
            return "hud text: no control characters";
        }
        n = strlen(rest);
        while (n > 0 && rest[n - 1] == ' ')
        {
            n--;
        }
        c->op = OP_HUD;
        c->a = k;
        {
            const unsigned char *u = (const unsigned char *)rest, *end = u + n;

            while (u < end)
            {
                unsigned int cp = *u;
                int more = 0, j;

                if (cp >= 0x80)
                {
                    more = cp >= 0xF0 ? 3 : cp >= 0xE0 ? 2 : cp >= 0xC2 ? 1 : -1;
                    if (cp >= 0xF8 || more < 0 || end - u <= more)
                    {
                        return "hud text: invalid UTF-8";
                    }
                    cp &= more == 3 ? 0x07u : more == 2 ? 0x0Fu : 0x1Fu;
                    for (j = 1; j <= more; j++)
                    {
                        if ((u[j] & 0xC0) != 0x80)
                        {
                            return "hud text: invalid UTF-8";
                        }
                        cp = (cp << 6) | (u[j] & 0x3Fu);
                    }
                    if ((more == 2 && cp < 0x800) || (more == 3 && cp < 0x10000) || cp > 0x10FFFF || (cp >= 0xD800 && cp <= 0xDFFF)
                        || (cp >= 0x80 && cp < 0xA0))
                    {
                        return "hud text: invalid UTF-8";
                    }
                }
                u += more + 1;
                if (c->ncp < POV_HUD_CHARS)
                {
                    c->cp[c->ncp++] = cp;
                }
            }
        }
        return NULL;
    }

    p = buf;
    for (;;)
    {
        while (*p == ' ' || *p == '\t')
        {
            *p++ = '\0';
        }
        if (*p == '\0')
        {
            break;
        }
        if (ntok == 10)
        {
            return "too many fields";
        }
        tok[ntok++] = p;
        while (*p != '\0' && *p != ' ' && *p != '\t')
        {
            p++;
        }
    }
    if (ntok == 0)
    {
        return "empty line";
    }

    memset(c, 0, sizeof(*c));
    if (strcmp(tok[0], "cell") == 0)
    {
        int k;

        if (ntok != 4)
        {
            return "cell needs <x> <y> <kind>";
        }
        c->op = OP_CELL;
        if ((err = parse_cell_coord(tok[1], &c->a)) != NULL || (err = parse_cell_coord(tok[2], &c->b)) != NULL)
        {
            return err;
        }
        k = kind_from_name(tok[3]);
        if (k >= 0)
        {
            c->kind = k;
            return NULL;
        }
        return "unknown kind";
    }
    if (strcmp(tok[0], "row") == 0)
    {
        if (ntok != 3)
        {
            return "row needs <y> <48 characters>";
        }
        c->op = OP_ROW;
        if ((err = parse_cell_coord(tok[1], &c->a)) != NULL)
        {
            return err;
        }
        if (strlen(tok[2]) != POVC_GRID)
        {
            return "row needs exactly 48 characters";
        }
        for (i = 0; i < POVC_GRID; i++)
        {
            int k = kind_from_char(tok[2][i]);

            if (k < 0)
            {
                return "bad character in row (use . # = T O R K P Q H)";
            }
            c->row[i] = (unsigned char)k;
        }
        return NULL;
    }
    if (strcmp(tok[0], "thing") == 0)
    {
        int k;

        if (ntok != 6 && !(POV_FALL_ON && ntok == 7))
        {
            return "thing needs <id> <kind> <x> <y> <angle>";
        }
        c->op = OP_THING;
        c->z = 0;
        if (!parse_int(tok[1], 0, POVC_MAX_THINGS - 1, &c->a))
        {
            return "id must be an integer 0..255";
        }
        c->kind = -1;
        for (k = 0; k < THING_KINDS; k++)
        {
            if (strcmp(tok[2], s_thing_kind[k].name) == 0)
            {
                c->kind = k;
            }
        }
        if (c->kind < 0)
        {
            return "unknown kind";
        }
        if ((err = parse_pos(tok[3], &c->x)) != NULL || (err = parse_pos(tok[4], &c->y)) != NULL
            || (err = parse_angle(tok[5], &c->angle)) != NULL)
        {
            return err;
        }
        if (ntok == 7 && !parse_int(tok[6], POV_Z_THING_MIN, POV_Z_THING_MAX, &c->z))
        {
            return "the height of a thing's feet must be an integer -2048..128 (units)";
        }
        return NULL;
    }
    if (strcmp(tok[0], "gone") == 0)
    {
        if (ntok != 2)
        {
            return "gone needs <id>";
        }
        c->op = OP_GONE;
        return parse_int(tok[1], 0, POVC_MAX_THINGS - 1, &c->a) ? NULL : "id must be an integer 0..255";
    }
    if (POV_FIGHT_ON && strcmp(tok[0], "shot") == 0)
    {
        if (ntok != 3)
        {
            return "shot needs <id> <angle>";
        }
        c->op = OP_SHOT;
        if (!parse_int(tok[1], 0, POVC_MAX_THINGS - 1, &c->a))
        {
            return "id must be an integer 0..255";
        }
        if (!s_things[c->a].used)
        {
            return "shot: no such thing";
        }
        return parse_angle(tok[2], &c->angle);
    }
    if (POV_FIGHT_ON && strcmp(tok[0], "hit") == 0)
    {
        if (ntok != 2)
        {
            return "hit needs <id>";
        }
        c->op = OP_HIT;
        if (!parse_int(tok[1], 0, POVC_MAX_THINGS - 1, &c->a))
        {
            return "id must be an integer 0..255";
        }
        return s_things[c->a].used ? NULL : "hit: no such thing";
    }
    if (strcmp(tok[0], "cam") == 0)
    {
        if (ntok != 4 && !(POV_FALL_ON && ntok == 5))
        {
            return "cam needs <x> <y> <angle>";
        }
        c->op = OP_CAM;
        c->z = 0;
        if ((err = parse_pos(tok[1], &c->x)) != NULL || (err = parse_pos(tok[2], &c->y)) != NULL
            || (err = parse_angle(tok[3], &c->angle)) != NULL)
        {
            return err;
        }
        if (ntok == 5 && !parse_int(tok[4], POV_Z_CAM_MIN, POV_Z_CAM_MAX, &c->z))
        {
            return "the height of the camera's feet must be an integer -128..128 (units)";
        }
        return NULL;
    }
    if (strcmp(tok[0], "light") == 0)
    {
        if (ntok != 2)
        {
            return "light needs <0..255>";
        }
        c->op = OP_LIGHT;
        return parse_int(tok[1], 0, 255, &c->a) ? NULL : "light must be an integer 0..255";
    }
    if (strcmp(tok[0], "next") == 0)
    {
        if (ntok > 2)
        {
            return "next needs [n]";
        }
        c->op = OP_NEXT;
        c->a = 1;
        if (ntok == 2 && !parse_int(tok[1], 1, POVC_MAX_NEXT, &c->a))
        {
            return "next count must be an integer 1..1000000";
        }
        return NULL;
    }
    if (strcmp(tok[0], "size") == 0)
    {
        if (ntok != 3)
        {
            return "size needs <width> <height>";
        }
        c->op = OP_SIZE;
        if (!parse_int(tok[1], POV_MIN_W, POV_MAX_W, &c->a) || !parse_int(tok[2], POV_MIN_H, POV_MAX_H, &c->b))
        {
            return "size must be integers, width 160..1280, height 100..800";
        }
        return NULL;
    }
    if (strcmp(tok[0], "origin") == 0)
    {
        if (ntok != 3)
        {
            return "origin needs <x> <y>";
        }
        c->op = OP_ORIGIN;
        if (!parse_int(tok[1], -POVC_MAX_ORIGIN, POVC_MAX_ORIGIN, &c->a)
            || !parse_int(tok[2], -POVC_MAX_ORIGIN, POVC_MAX_ORIGIN, &c->b))
        {
            return "origin must be integers within +-1,000,000";
        }
        return NULL;
    }
    if (strcmp(tok[0], "daytime") == 0)
    {
        if (ntok != 2)
        {
            return "daytime needs <minutes>";
        }
        c->op = OP_DAYTIME;
        return parse_int(tok[1], 0, 1439, &c->a) ? NULL : "daytime must be an integer 0..1439 (minutes since midnight)";
    }
    if (strcmp(tok[0], "clock") == 0)
    {
        double v;

        if (ntok != 2)
        {
            return "clock needs <unix_utc_seconds>";
        }
        c->op = OP_CLOCK;
        // parse_int takes at most 9 characters: a time in seconds has 10 (a double holds it exactly)
        if (!parse_double(tok[1], &v) || v != floor(v) || v < 0.0 || v > POVC_MAX_CLOCK || strpbrk(tok[1], ".eE") != NULL)
        {
            return "clock must be an integer 0..4102444800 (seconds since 1970-01-01 UTC)";
        }
        c->x = v;
        return NULL;
    }
    if (strcmp(tok[0], "place") == 0)
    {
        if (ntok != 3)
        {
            return "place needs <latitude> <longitude>";
        }
        c->op = OP_PLACE;
        if (!parse_double(tok[1], &c->x) || !parse_double(tok[2], &c->y) || c->x < -90.0 || c->x > 90.0 || c->y < -180.0 || c->y > 180.0)
        {
            return "place must be a latitude -90..90 and a longitude -180..180 (degrees, decimal; north and east positive)";
        }
        return NULL;
    }
#ifndef POV_NO_SHADOWS
    if (strcmp(tok[0], "shadows") == 0)
    {
        if (ntok != 2)
        {
            return "shadows needs 0 or 1";
        }
        c->op = OP_SHADOWS;
        return parse_int(tok[1], 0, 1, &c->a) ? NULL : "shadows must be 0 or 1";
    }
#endif
    if (strcmp(tok[0], "world") == 0)
    {
        return parse_world(tok, ntok, c);
    }
    if (strcmp(tok[0], "shaft") == 0)
    {
        if (ntok != 4)
        {
            return "shaft needs <x> <y> <height>";
        }
        c->op = OP_SHAFT;
        if ((err = parse_cell_coord(tok[1], &c->a)) != NULL || (err = parse_cell_coord(tok[2], &c->b)) != NULL)
        {
            return err;
        }
        return parse_int(tok[3], POV_LIFT_MIN, POV_LIFT_MAX, &c->w[0]) ? NULL : "the height of a shaft floor must be an integer -512..100 (units)";
    }
    if (strcmp(tok[0], "below") == 0)
    {
        return parse_below(tok, ntok, c);
    }
    if (strcmp(tok[0], "cube") == 0)
    {
        return parse_cube(tok, ntok, c);
    }
    if (strcmp(tok[0], "nocube") == 0)
    {
        if (ntok != 2)
        {
            return "nocube needs <id>";
        }
        c->op = OP_NOCUBE;
        return parse_int(tok[1], 0, POVC_MAX_CUBES - 1, &c->a) ? NULL : "id must be an integer 0..63";
    }
    if (strcmp(tok[0], "clouds") == 0)
    {
        if (ntok != 2)
        {
            return "clouds needs <seconds>";
        }
        c->op = OP_CLOUDS;
        return parse_int(tok[1], 0, POVC_MAX_CLOUDS, &c->a) ? NULL : "clouds must be an integer 0..10,000,000 (seconds)";
    }
    if (POV_EFFECTS_ON && strcmp(tok[0], "plague") == 0)
    {
        if (ntok != 4)
        {
            return "plague needs <x> <y> <mask>";
        }
        c->op = OP_PLAGUE;
        if ((err = parse_cell_coord(tok[1], &c->a)) != NULL || (err = parse_cell_coord(tok[2], &c->b)) != NULL)
        {
            return err;
        }
        return parse_int(tok[3], 0, 3, &c->kind) ? NULL : "plague mask must be an integer 0..3";
    }
    if (POV_EFFECTS_ON && strcmp(tok[0], "flare") == 0)
    {
        if (ntok != 2)
        {
            return "flare needs <strength>";
        }
        c->op = OP_FLARE;
        return parse_int(tok[1], 0, 1000, &c->a) ? NULL : "flare strength must be an integer 0..1000";
    }
    if (POV_EFFECTS_ON && strcmp(tok[0], "blast") == 0)
    {
        if (ntok != 4)
        {
            return "blast needs <x> <y> <strength>";
        }
        c->op = OP_BLAST;
        if ((err = parse_pos(tok[1], &c->x)) != NULL || (err = parse_pos(tok[2], &c->y)) != NULL)
        {
            return err;
        }
        return parse_int(tok[3], 1, 9, &c->a) ? NULL : "blast strength must be an integer 1..9";
    }
    if (POV_EFFECTS_ON && strcmp(tok[0], "throw") == 0)
    {
        if (ntok != 5)
        {
            return "throw needs <id> <x0> <y0> <ms>";
        }
        c->op = OP_THROW;
        if (!parse_int(tok[1], 0, POVC_MAX_THINGS - 1, &c->a))
        {
            return "id must be an integer 0..255";
        }
        if (!s_things[c->a].used)
        {
            return "throw: no such thing";
        }
        if ((err = parse_pos(tok[2], &c->x)) != NULL || (err = parse_pos(tok[3], &c->y)) != NULL)
        {
            return err;
        }
        return parse_int(tok[4], 100, 5000, &c->b) ? NULL : "throw time must be an integer 100..5000 (ms)";
    }
    if (POV_EFFECTS_ON && strcmp(tok[0], "comet") == 0)
    {
        static const long lo[7] = { -100000, -100000, -1000, -100000, -100000, -1000, 1 };
        static const long hi[7] = { 100000, 100000, 1000, 100000, 100000, 1000, 600000 };
        size_t n;
        int i;

        if (ntok != 3 && ntok != 9)
        {
            return "comet needs <id> end or <id> <x0> <y0> <z0> <x1> <y1> <z1> <ms>";
        }
        n = strlen(tok[1]);
        if (n < 1 || n >= sizeof(c->name) || strspn(tok[1], "abcdefghijklmnopqrstuvwxyz0123456789_-") != n)
        {
            return "comet id must be 1..23 characters of a-z 0-9 _ -";
        }
        c->op = OP_COMET;
        memcpy(c->name, tok[1], n + 1);
        if (ntok == 3)
        {
            c->cm[6] = 0;
            return strcmp(tok[2], "end") == 0 ? NULL : "comet: after the id only end or the track";
        }
        for (i = 0; i < 7; i++)
        {
            if (!parse_int(tok[2 + i], lo[i], hi[i], &c->cm[i]))
            {
                return "comet: x y z within +-100000, +-100000, +-1000 and ms 1..600000";
            }
        }
        return NULL;
    }
    if (strcmp(tok[0], "quit") == 0)
    {
        if (ntok != 1)
        {
            return "quit takes no arguments";
        }
        c->op = OP_QUIT;
        return NULL;
    }
    return "unknown command";
}


// ---------------------------------------------------------------------------------------
// The solar flare and the comet (cos20 #923, COSMERGON.md, "Effects")
// ---------------------------------------------------------------------------------------
// `flare s` (s 0..1000, the share of the eruption still to run): the strength follows s, at most one thousandth in 105/1000 of a step
// (a full swing takes 3 s, that is the fade in and the fade out). It tints the palette gold and overexposes it (pal_apply, in 32 steps),
// puts the sun disc on the sky (three phases, changing at most every POV_FLARE_BEAT steps = 2.9 a second: WCAG 2.3.1), a few sparks and
// a crackle at the edge of the picture; all of them are drawn from the same beat, so nothing flashes faster than that.
#define POV_FLARE_BEAT   12
#define POV_FLARE_SWING  105            // steps a full swing 0..1000 takes: 3 s
#define POV_FLARE_LEVELS 32
#define POV_SUN_AZIMUTH  50.0           // degrees, counter-clockwise from east, where the sun disc stands in the world
#define POV_SUN_ELEVATION 17.0
#define POV_SUN_SIZE_DEG 14.0           // its angular width
#define POV_SKY_FIRST    156            // tools/theme_art.py SKY_FIRST: the sky's gradient indices (the disc is drawn only on them)
#define POV_SKY_BANDS    16             // tools/make_theme.py SKY_BANDS
static unsigned long s_drawn_step_effects = 0;   // the clock at the last frame, as the effects saw it
static int s_flare_target = 0;
static int s_flare_cur = 0;             // 0..1000
static unsigned long s_flare_at = 0;    // the clock when s_flare_cur was last moved
static int s_flare_level = 0;           // the tint now in the palette, 0..POV_FLARE_LEVELS
static unsigned char s_base_pal[768];
static int s_base_pal_set = 0;

static void pal_apply(void)
{
    static const int mix[3] = { 0xff, 0xc4, 0x6a };
    unsigned char out[768];
    const double f = s_flare_level / (double)POV_FLARE_LEVELS;
    int i;

    if (!s_base_pal_set)
    {
        return;
    }
    for (i = 0; i < 768; i++)
    {
        double v = s_base_pal[i];

        v += (mix[i % 3] - v) * 0.28 * f;       // the gold of the eruption
        v *= 1.0 + 0.10 * f;                    // overexposed: the light colours clip
        out[i] = (unsigned char)(v > 255.0 ? 255 : v + 0.5);
    }
    I_SetPalette(out);
}

// Sets the palette the scene has by itself (the time of day, the theme's PLAYPAL) and puts the flare's tint on it.
static void pal_set(const unsigned char *pal)
{
    memcpy(s_base_pal, pal, sizeof(s_base_pal));
    s_base_pal_set = 1;
    pal_apply();
}

// A picture of the theme (lump of the picture format) as plain indices, 255 where nothing is.
typedef struct
{
    int w, h, left, top;
    unsigned char *px;
} pov_pic_t;

static int pic_load(pov_pic_t *pic, const char *name)
{
    const int lump = W_CheckNumForName((char *)name);
    const unsigned char *data;
    int x, y;

    if (lump < 0)
    {
        return 0;
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    pic->w = (short)(data[0] | data[1] << 8);
    pic->h = (short)(data[2] | data[3] << 8);
    pic->left = (short)(data[4] | data[5] << 8);
    pic->top = (short)(data[6] | data[7] << 8);
    pic->px = Z_Malloc((size_t)pic->w * pic->h, PU_STATIC, NULL);
    memset(pic->px, 255, (size_t)pic->w * pic->h);
    for (x = 0; x < pic->w; x++)
    {
        const unsigned char *post = data + (data[8 + 4 * x] | data[9 + 4 * x] << 8 | data[10 + 4 * x] << 16 | data[11 + 4 * x] << 24);

        while (*post != 0xff)
        {
            for (y = 0; y < post[1]; y++)
            {
                pic->px[(size_t)(post[0] + y) * pic->w + x] = post[3 + y];
            }
            post += post[1] + 4;
        }
    }
    return 1;
}

static pov_pic_t s_sun[3], s_spark[3];
static int s_flare_art = -1;            // -1 not looked for yet, 0 none, 1 the theme has the sun and the sparks

static int flare_art(void)
{
    if (s_flare_art < 0)
    {
        static const char *const sun[3] = { "POVSUN0", "POVSUN1", "POVSUN2" }, *const spark[3] = { "POVSPK0", "POVSPK1", "POVSPK2" };
        int p;

        s_flare_art = s_theme_on;
        for (p = 0; p < 3 && s_flare_art; p++)
        {
            s_flare_art = pic_load(&s_sun[p], sun[p]) && pic_load(&s_spark[p], spark[p]);
        }
    }
    return s_flare_art;
}

// The strength follows the target at most as fast as the swing; a new palette when the level of the tint changes.
static void flare_update(void)
{
    const unsigned long passed = s_step - s_flare_at;
    int level;

    s_flare_at = s_step;
    if (s_flare_cur != s_flare_target)
    {
        const long way = (long)(passed > POV_FLARE_SWING ? POV_FLARE_SWING : passed) * 1000 / POV_FLARE_SWING;

        s_flare_cur = s_flare_target > s_flare_cur ? (s_flare_cur + way > s_flare_target ? s_flare_target : (int)(s_flare_cur + way))
                                                   : (s_flare_cur - way < s_flare_target ? s_flare_target : (int)(s_flare_cur - way));
    }
    level = (s_flare_cur * POV_FLARE_LEVELS + 500) / 1000;
    if (level != s_flare_level)
    {
        s_flare_level = level;
        pal_apply();
    }
}

static unsigned flare_hash(unsigned a, unsigned b)
{
    unsigned h = a * 0x9E3779B1u ^ (b + 0x7F4A7C15u) * 0x85EBCA6Bu;

    h ^= h >> 15;
    h *= 0xC2B2AE35u;
    return h ^ (h >> 13);
}

static void px_put(int x, int y, unsigned char v)
{
    if (x >= 0 && y >= 0 && x < pov_view_w && y < pov_view_h)
    {
        I_VideoBuffer[(size_t)y * pov_stride + x] = v;
    }
}

// The pulse the sun and the sparks follow: 0, 1, 2, 1, 0 ... one phase for POV_FLARE_BEAT steps.
static int flare_pulse(unsigned long step)
{
    static const int seq[4] = { 0, 1, 2, 1 };

    return seq[(step / POV_FLARE_BEAT) % 4];
}

static void flare_draw_pic(const pov_pic_t *pic, int cx, int cy, double scale, int sky_only)
{
    const int w = (int)(pic->w * scale + 0.5), h = (int)(pic->h * scale + 0.5);
    int x, y;

    for (y = 0; y < h; y++)
    {
        for (x = 0; x < w; x++)
        {
            const int sx = (int)(x / scale), sy = (int)(y / scale);
            const int dx = cx - (int)(pic->left * scale) + x, dy = cy - (int)(pic->top * scale) + y;
            unsigned char v;

            if (sx >= pic->w || sy >= pic->h || dx < 0 || dy < 0 || dx >= pov_view_w || dy >= pov_view_h)
            {
                continue;
            }
            v = pic->px[(size_t)sy * pic->w + sx];
            if (v == 255)
            {
                continue;
            }
            if (sky_only)
            {
                const unsigned char under = I_VideoBuffer[(size_t)dy * pov_stride + dx];

                if (under < POV_SKY_FIRST || under >= POV_SKY_FIRST + POV_SKY_BANDS)
                {
                    continue;
                }
            }
            I_VideoBuffer[(size_t)dy * pov_stride + dx] = v;
        }
    }
}

// The flare on the finished 8-bit picture: the sun disc on the sky where the sky shows, sparks and the crackle at the edge.
static void flare_overlay(void)
{
    const unsigned beat = (unsigned)(s_step / POV_FLARE_BEAT);
    const int pulse = flare_pulse(s_step);
    const double proj = projection / (double)FRACUNIT;
    const double unit = pov_view_w / 640.0;
    const int n_sparks = (s_flare_level * 12 + POV_FLARE_LEVELS - 1) / POV_FLARE_LEVELS;
    const int n_crackle = (s_flare_level * 40 + POV_FLARE_LEVELS - 1) / POV_FLARE_LEVELS;
    const unsigned char bright = s_theme_on ? 14 : 4;     // the own colour's t0 (theme_art.I_ROLE), else Doom's near white
    int k;

    if (s_flare_level <= 0 || !POV_EFFECTS_ON)
    {
        return;
    }
    if (flare_art())
    {
        // with a clock the eruption's sun is THE sun (where the astronomy puts it); under the horizon there is none: only the tint
        const pov_bodies_t *bodies = POV_SkyBodies();
        const double sun_az = bodies->on ? bodies->sun_az : POV_SUN_AZIMUTH;
        const double sun_el = bodies->on ? bodies->sun_el : POV_SUN_ELEVATION;
        const double diff = (double)(int32_t)(to_bam(sun_az) - viewangle) * 360.0 / 4294967296.0;

        if (fabs(diff) < 80.0 && s_flare_level >= 2 && sun_el > 0.0)
        {
            const double rad = diff * M_PI / 180.0;
            const int cx = centerx - (int)(tan(rad) * proj);
            const int cy = centery - (int)(tan(sun_el * M_PI / 180.0) / cos(rad) * proj);
            const double width = 2.0 * tan(POV_SUN_SIZE_DEG * M_PI / 360.0) * proj;
            const double grow = 0.55 + 0.45 * s_flare_cur / 1000.0;

            flare_draw_pic(&s_sun[pulse], cx, cy, width * grow / s_sun[pulse].w, 1);
        }
        for (k = 0; k < n_sparks; k++)
        {
            const unsigned h = flare_hash(beat, (unsigned)k);
            const int x = (int)(h % (unsigned)pov_view_w), y = (int)((h >> 12) % (unsigned)(pov_view_h * 7 / 10));

            flare_draw_pic(&s_spark[(h >> 24) % 3], x, y, unit * (0.7 + (double)((h >> 8) & 7) / 10.0), 0);
        }
    }
    for (k = 0; k < n_crackle; k++)
    {
        // a jagged line of 6..22 points running in from one of the four edges
        const unsigned h = flare_hash(beat ^ 0x5bd1e995u, (unsigned)k);
        const int edge = (int)(h & 3), len = 6 + (int)((h >> 2) % 17);
        const int span = (edge < 2) ? pov_view_w : pov_view_h;
        int along = (int)((h >> 8) % (unsigned)span), depth, drift = 0;

        for (depth = 0; depth < len; depth++)
        {
            const unsigned j = flare_hash(h, (unsigned)depth);
            int x, y;

            drift += (int)(j % 3) - 1;
            x = edge == 0 ? along + drift : edge == 1 ? along + drift : edge == 2 ? depth : pov_view_w - 1 - depth;
            y = edge == 0 ? depth : edge == 1 ? pov_view_h - 1 - depth : along + drift;
            px_put(x, y, bright);
        }
    }
}

// The comet (`comet <id> x0 y0 z0 x1 y1 z1 ms`, `comet <id> end`): the sprites of the theme's MISL A..H (head, fire, smoke, the flash),
// flown along the line from (x0, y0, z0) to (x1, y1, z1) in `ms`; squares as in `cell` (the centre of the square), z in storeys over the camera's
// level. The trail is six more sprites behind the head along the line. When the head reaches z = 0 (the level of the camera's floor) it
// is the impact: the head and the trail are gone and the flash is shown for POV_COMET_FLASH steps. The hole is the `cell` lines'.
#define POV_COMET_FLASH   14
#define POV_COMET_FLASH_NEAR 640        // units: nearer than this the flash would fill the picture, it is not shown
typedef struct
{
    int           used;
    char          name[24];
    double        p0[3], p1[3];         // units
    unsigned long start, steps;
    long          impact;               // the step the head reached the level, -1 not yet
    int           linked[POV_COMET_PIECES];
    mobj_t        mo[POV_COMET_PIECES];
} comet_t;
static comet_t s_comets[POV_COMETS];
static int s_comet_art = -1;            // -1 not looked for yet; 0 none; 1 the eight pictures of the theme
static const int s_comet_back[POV_COMET_PIECES] = { 0, 110, 200, 310, 420, 540, 660, 0 };   // units behind the head; the last is the flash

static int comet_art(void)
{
    if (s_comet_art < 0)
    {
        s_comet_art = s_theme_on && sprites[SPR_MISL].numframes >= POV_COMET_PIECES;
    }
    return s_comet_art;
}

static void comet_unlink(comet_t *c)
{
    int i;

    for (i = 0; i < POV_COMET_PIECES; i++)
    {
        if (c->linked[i])
        {
            P_UnsetThingPosition(&c->mo[i]);
            c->linked[i] = 0;
        }
    }
}

static void comet_place(comet_t *c, int piece, double x, double y, double z)
{
    mobj_t *mo = &c->mo[piece];

    if (c->linked[piece])
    {
        P_UnsetThingPosition(mo);
    }
    memset(mo, 0, sizeof(*mo));
    mo->x = (fixed_t)floor(x * 65536.0 + 0.5);
    mo->y = (fixed_t)floor(y * 65536.0 + 0.5);
    mo->z = (fixed_t)floor(z * 65536.0 + 0.5);
    mo->sprite = SPR_MISL;
    mo->frame = (piece < 3 || piece == 7 ? FF_FULLBRIGHT : 0) | piece;
    mo->flags = MF_NOBLOCKMAP;
    P_SetThingPosition(mo);
    c->linked[piece] = 1;
}

static comet_t *comet_find(const char *name, int make)
{
    int i, free_slot = -1;

    for (i = 0; i < POV_COMETS; i++)
    {
        if (s_comets[i].used && strcmp(s_comets[i].name, name) == 0)
        {
            return &s_comets[i];
        }
        if (!s_comets[i].used && free_slot < 0)
        {
            free_slot = i;
        }
    }
    if (!make || free_slot < 0)
    {
        return NULL;
    }
    memset(&s_comets[free_slot], 0, sizeof(s_comets[free_slot]));
    snprintf(s_comets[free_slot].name, sizeof(s_comets[free_slot].name), "%s", name);
    s_comets[free_slot].used = 1;
    return &s_comets[free_slot];
}

static void comet_set(const command_t *c)
{
    comet_t *comet;
    int i;

    if (c->cm[6] == 0)
    {
        comet = comet_find(c->name, 0);
        if (comet != NULL)
        {
            comet_unlink(comet);
            comet->used = 0;
            s_dirty = 1;
        }
        return;
    }
    comet = comet_find(c->name, 1);
    if (comet == NULL)
    {
        return;         // all POV_COMETS are flying: another one is not shown
    }
    comet_unlink(comet);
    comet->p0[0] = (c->cm[0] + 0.5) * POV_CELL_SIZE;
    comet->p0[1] = (c->cm[1] + 0.5) * POV_CELL_SIZE;
    comet->p0[2] = c->cm[2] * (double)POV_H_RING;
    comet->p1[0] = (c->cm[3] + 0.5) * POV_CELL_SIZE;
    comet->p1[1] = (c->cm[4] + 0.5) * POV_CELL_SIZE;
    comet->p1[2] = c->cm[5] * (double)POV_H_RING;
    comet->start = s_step;
    comet->steps = (unsigned long)POV_MS_STEPS((unsigned long)c->cm[6]);
    if (comet->steps < 1)
    {
        comet->steps = 1;
    }
    comet->impact = -1;
    for (i = 0; i < 2; i++)
    {
        comet->p0[i] += POV_ORIGIN;
        comet->p1[i] += POV_ORIGIN;
    }
    s_dirty = 1;
}

// Where the head is at a step, and the way along the line (0..1).
static double comet_at(const comet_t *c, unsigned long step, double *at)
{
    double f = (double)(step - c->start) / (double)c->steps;
    int i;

    f = f < 0 ? 0 : f > 1 ? 1 : f;
    for (i = 0; i < 3; i++)
    {
        at[i] = c->p0[i] + (c->p1[i] - c->p0[i]) * f;
    }
    return f;
}

static void comet_update(void)
{
    int k, i;

    for (k = 0; k < POV_COMETS; k++)
    {
        comet_t *c = &s_comets[k];
        double head[3], dir[3], len;
        unsigned long now;

        if (!c->used)
        {
            continue;
        }
        now = s_step;
        comet_at(c, now, head);
        if (c->impact < 0 && head[2] <= 0.0 && c->p0[2] > 0.0)
        {
            c->impact = (long)now;
        }
        for (i = 0; i < 3; i++)
        {
            dir[i] = c->p1[i] - c->p0[i];
        }
        len = sqrt(dir[0] * dir[0] + dir[1] * dir[1] + dir[2] * dir[2]);
        if (len < 1.0)
        {
            len = 1.0;
        }
        comet_unlink(c);
        if (!comet_art())
        {
            continue;
        }
        if (c->impact < 0)
        {
            for (i = 0; i < POV_COMET_PIECES - 1; i++)
            {
                comet_place(c, i, head[0] - dir[0] / len * s_comet_back[i], head[1] - dir[1] / len * s_comet_back[i],
                            head[2] - dir[2] / len * s_comet_back[i]);
            }
        }
        else if ((long)now - c->impact < POV_COMET_FLASH)
        {
            const double dx = head[0] - viewx / (double)FRACUNIT, dy = head[1] - viewy / (double)FRACUNIT;

            if (sqrt(dx * dx + dy * dy) >= POV_COMET_FLASH_NEAR)
            {
                comet_place(c, 7, head[0], head[1], 0.0);
            }
        }
    }
}

// The explosion (`blast <x> <y> <n>`) and the dust of a collapse (no line: settle notes the walls and towers that begin to come
// down). Both are things of their own, linked every picture, cut by walls like any sprite: the theme's MISL (flash, fire, dark
// smoke) and BEXP (chunks, dust, the stages of dissolving). All times are steps (35 a second), all directions come from the place.
#define POV_BLAST_STEPS       57
#define POV_BLAST_FLASH       3
#define POV_BLAST_FLASH_NEAR  256     // units: nearer than this the flash is not shown
#define POV_BLAST_FLASH_GAP   12      // steps from one flash to the next: under three a second (WCAG 2.3.1)
#define POV_BLAST_FIRE        16
#define POV_BLAST_FIRE_NEAR   96
#define POV_PUFF_NEAR         64      // smoke, dust and chunks: nearer than this one would cover the picture
#define POV_BLAST_CLOSE       192     // an explosion or a collapse nearer than this shows the small pictures only
#define POV_WALL_DUST_STEPS   34
#define POV_TOWER_DUST_STEPS  50
#define POV_WALL_DUST_PIECES  1
#define POV_TOWER_DUST_PIECES 8       // per cell of the tower: a puff on each open side (four at most), a cloud on top, three chunks
enum { FX_FIRE_L = 1, FX_FIRE_S = 2, FX_PALE_L = 3, FX_PALE_S = 4, FX_SMOKE_L = 5, FX_SMOKE_S = 6, FX_FLASH = 7 };     // MISL
enum { BX_CHUNK = 0, BX_DUST_S = 2, BX_DUST_L, BX_DUST_HALF, BX_DUST_QUARTER, BX_SMOKE_HALF, BX_SMOKE_QUARTER, BX_PALE_HALF,
       BX_PALE_QUARTER, BX_CHUNK_TOWER, BX_FRAMES = BX_CHUNK_TOWER + 2 };                                             // BEXP

typedef struct
{
    int    linked;
    mobj_t mo;
} fx_piece_t;

typedef struct
{
    int           used, flash, n;
    unsigned long start, order;
    double        x, y;                 // units
    int           wx, wy;               // the same place in the world, units: the directions of its pieces come from it
    fx_piece_t    piece[POV_BLAST_PIECES];
} blast_t;

typedef struct
{
    int           cell;                 // -1 free
    int           tower;
    unsigned long start;
} fall_t;

static blast_t s_blasts[POV_BLASTS];
static unsigned long s_blast_order = 0, s_flash_start = 0;
static fall_t s_falls[POV_DUST_PIECES];         // each has at least one piece
static fx_piece_t s_dust[POV_DUST_PIECES];
static int s_falls_n = 0;

static int blast_art(void)
{
    return s_theme_on && sprites[SPR_MISL].numframes > FX_FLASH && sprites[SPR_BEXP].numframes >= BX_FRAMES;
}

static void fx_unlink(fx_piece_t *piece, int n)
{
    int i;

    for (i = 0; i < n; i++)
    {
        if (piece[i].linked)
        {
            P_UnsetThingPosition(&piece[i].mo);
            piece[i].linked = 0;
        }
    }
}

// The distance of a point on the ground from the camera, units.
static double fx_distance(double x, double y)
{
    const mobj_t *cam = players[consoleplayer].mo;

    return flat_length(x - cam->x / 65536.0, y - cam->y / 65536.0);
}

static double fx_floor(double x, double y)
{
    return body_floor(R_PointInSubsector((fixed_t)(x * 65536.0), (fixed_t)(y * 65536.0))->sector) / 65536.0;
}

// The next piece of `piece`: at (x, y), `z` units over the floor there; nothing if the camera is nearer than `near_` or all are taken.
static void fx_place(fx_piece_t *piece, int *used, int max, spritenum_t sprite, int frame, double x, double y, double z, double near_)
{
    mobj_t *mo;

    if (*used >= max || fx_distance(x, y) < near_)
    {
        return;
    }
    mo = &piece[*used].mo;
    memset(mo, 0, sizeof(*mo));
    mo->x = (fixed_t)floor(x * 65536.0 + 0.5);
    mo->y = (fixed_t)floor(y * 65536.0 + 0.5);
    mo->z = (fixed_t)floor((fx_floor(x, y) + z) * 65536.0 + 0.5);
    mo->sprite = sprite;
    mo->frame = frame;
    mo->flags = MF_NOBLOCKMAP;
    P_SetThingPosition(mo);
    piece[*used].linked = 1;
    (*used)++;
}

static unsigned fx_hash(int wx, int wy, unsigned salt)
{
    return cell_hash(wx, wy, salt) >> 8;
}

static void blast_set(double x, double y, int n)
{
    blast_t *b = &s_blasts[0];
    int i;

    if (!blast_art())
    {
        return;
    }
    for (i = 1; i < POV_BLASTS; i++)        // a free one, else the oldest
    {
        if (b->used && (!s_blasts[i].used || s_blasts[i].order < b->order))
        {
            b = &s_blasts[i];
        }
    }
    fx_unlink(b->piece, POV_BLAST_PIECES);
    b->used = 1;
    b->n = n;
    b->x = x;
    b->y = y;
    b->wx = (int)floor(x - POV_ORIGIN) + s_origin_x * POV_CELL_SIZE;
    b->wy = (int)floor(y - POV_ORIGIN) + s_origin_y * POV_CELL_SIZE;
    b->start = fight_now();
    b->order = ++s_blast_order;
    b->flash = s_blast_order == 1 || b->start - s_flash_start >= POV_BLAST_FLASH_GAP;
    if (b->flash)
    {
        s_flash_start = b->start;
    }
    s_dirty = 1;
}

static void blast_draw(blast_t *b, long age)
{
    const mobj_t *cam = players[consoleplayer].mo;
    const double turn = (double)(fx_hash(b->wx, b->wy, 4001u) % 360) * M_PI / 180.0;
    const double cx = cos(turn), cy = sin(turn);
    const int clouds = b->n >= 4 ? 6 : 4, chunks = b->n >= 4 ? 6 : 4, smokes = b->n >= 4 ? 2 : 1;
    const int close = fx_distance(b->x, b->y) < POV_BLAST_CLOSE;
    int used = 0, i;

#define BLAST_PIECE(sprite, frame, x, y, z, near_) fx_place(b->piece, &used, POV_BLAST_PIECES, sprite, frame, x, y, z, near_)
    if (age < POV_BLAST_FLASH && b->flash && fx_distance(b->x, b->y) >= POV_BLAST_FLASH_NEAR)
    {
        // a little behind the fire, so that the rays show around it
        const double dx = b->x - cam->x / 65536.0, dy = b->y - cam->y / 65536.0, len = flat_length(dx, dy);

        BLAST_PIECE(SPR_MISL, FF_FULLBRIGHT | FX_FLASH, b->x + 8.0 * dx / len, b->y + 8.0 * dy / len, 70.0, 0.0);
    }
    if (age < POV_BLAST_FIRE)
    {
        const double z = 20.0 + 60.0 * (double)age / (POV_BLAST_FIRE - 1);
        const int frame = FF_FULLBRIGHT | (close || age < 4 || age >= 11 ? FX_FIRE_S : FX_FIRE_L);

        BLAST_PIECE(SPR_MISL, frame, b->x, b->y, z, POV_BLAST_FIRE_NEAR);
        if (b->n >= 2)
        {
            BLAST_PIECE(SPR_MISL, frame, b->x + 50.0 * cx, b->y + 50.0 * cy, z * 0.6 + 10.0, POV_BLAST_FIRE_NEAR);
            BLAST_PIECE(SPR_MISL, frame, b->x - 50.0 * cx, b->y - 50.0 * cy, z * 0.8 + 30.0, POV_BLAST_FIRE_NEAR);
        }
    }
    for (i = 0; i < smokes; i++)            // the dark smoke: small, large, then it dissolves
    {
        const long t = age - 8 - 4 * i;

        if (t >= 0 && t < (close ? 30 : 43))     // close: the small puff, gone before it would dissolve
        {
            const double off = 60.0 * i;
            const spritenum_t sprite = t < 30 ? SPR_MISL : SPR_BEXP;
            const int frame = t < 8 || close ? FX_SMOKE_S : t < 30 ? FX_SMOKE_L : t < 37 ? BX_SMOKE_HALF : BX_SMOKE_QUARTER;

            BLAST_PIECE(sprite, frame, b->x - off * cy, b->y + off * cx, 40.0 + 110.0 * (double)t / 42.0, POV_PUFF_NEAR);
        }
    }
    if (age >= 4)                           // the dust along the ground: fast outward at first, then slow
    {
        const double k = (double)(age - 4) / (POV_BLAST_STEPS - 5);
        const double r = 30.0 + 100.0 * (1.0 - (1.0 - k) * (1.0 - k));
        const int frame = age < 12 || close ? BX_DUST_S : age < 36 ? BX_DUST_L : age < 47 ? BX_DUST_HALF : BX_DUST_QUARTER;

        for (i = 0; i < clouds && (!close || age < 47); i++)
        {
            const double a = turn + M_PI / 4.0 + 2.0 * M_PI * i / clouds;

            BLAST_PIECE(SPR_BEXP, frame, b->x + r * cos(a), b->y + r * sin(a), (age < 12 ? 18.0 : 30.0) + 10.0 * k, POV_PUFF_NEAR);
        }
    }
    for (i = 0; i < chunks; i++)            // thrown outward in an arc, gone when they touch the ground
    {
        const unsigned h = fx_hash(b->wx, b->wy, 4100u + (unsigned)i);
        const long flight = 24 + (long)(h % 8);

        if (age < flight)
        {
            const double k = (double)age / (double)flight;
            const double r = k * (100.0 + (double)((h >> 3) % 81)), high = 60.0 + (double)((h >> 10) % 51);
            const double a = turn + 2.0 * M_PI * i / chunks + (double)((h >> 6) % 30) * M_PI / 180.0;

            BLAST_PIECE(SPR_BEXP, BX_CHUNK + (i & 1), b->x + r * cos(a), b->y + r * sin(a), 6.0 + 4.0 * high * k * (1.0 - k), POV_PUFF_NEAR);
        }
    }
#undef BLAST_PIECE
}

// Takes the walls and towers noted since the last picture; when their pieces do not all fit, every second cell of them.
static void dust_take(void)
{
    int c, i, live = 0, need = 0, seen = 0, stride;

    for (i = 0; i < s_falls_n; i++)
    {
        live += s_falls[i].tower ? POV_TOWER_DUST_PIECES : POV_WALL_DUST_PIECES;
    }
    for (c = 0; c < POVC_CELLS; c++)
    {
        need += s_fall_new[c] == 0 ? 0 : s_fall_new[c] == 2 ? POV_TOWER_DUST_PIECES : POV_WALL_DUST_PIECES;
    }
    stride = live + need > POV_DUST_PIECES ? 2 : 1;
    for (c = 0; c < POVC_CELLS; c++)
    {
        const int pieces = s_fall_new[c] == 2 ? POV_TOWER_DUST_PIECES : POV_WALL_DUST_PIECES;

        if (s_fall_new[c] != 0 && seen++ % stride == 0 && live + pieces <= POV_DUST_PIECES && blast_art())
        {
            s_falls[s_falls_n].cell = c;
            s_falls[s_falls_n].tower = s_fall_new[c] == 2;
            s_falls[s_falls_n].start = s_step;
            s_falls_n++;
            live += pieces;
        }
        s_fall_new[c] = 0;
    }
    s_fall_new_n = 0;
}

// Is the cell (window coordinates) part of a tower that has come down?
static int tower_down_at(int cx, int cy)
{
    return cx >= 0 && cx < POVC_GRID && cy >= 0 && cy < POVC_GRID && s_kind_of[cy * POVC_GRID + cx] == K_TOWER_DOWN;
}

// The dust of one cell at `age` steps. 0: it is over.
static int dust_draw(const fall_t *f, long age, int *used)
{
    static const signed char side[4][2] = { { 1, 0 }, { 0, 1 }, { -1, 0 }, { 0, -1 } };
    const mobj_t *cam = players[consoleplayer].mo;
    const int cx = f->cell % POVC_GRID, cy = f->cell / POVC_GRID;
    const int wx = (cx + s_origin_x) * POV_CELL_SIZE, wy = (cy + s_origin_y) * POV_CELL_SIZE;
    const double x = POV_ORIGIN + (cx + 0.5) * POV_CELL_SIZE, y = POV_ORIGIN + (cy + 0.5) * POV_CELL_SIZE;
    const long steps = f->tower ? POV_TOWER_DUST_STEPS : POV_WALL_DUST_STEPS;
    const long t = age - (long)(fx_hash(wx, wy, 4200u) % (f->tower ? 4 : 6));     // the cells of a wall do not start as one
    const double k = (double)t / (double)steps;
    const int close = fx_distance(x, y) < POV_BLAST_CLOSE;
    const int stage = k < 0.18 || close ? 0 : k < 0.62 ? 1 : k < 0.8 ? 2 : 3;       // small, large, half, a quarter
    double mx = 0.0, my = 0.0;          // from the middle of this cell to the middle of its tower, cells
    int i, dx, dy, n = 0;

#define DUST_PIECE(sprite, frame, x, y, z) fx_place(s_dust, used, POV_DUST_PIECES, sprite, frame, x, y, z, POV_PUFF_NEAR)
    if (!f->tower)
    {
        // one puff at the foot of the side towards the camera, just outside the cell
        const double vx = cam->x / 65536.0 - x, vy = cam->y / 65536.0 - y;
        const double m = fmax(1.0, fmax(fabs(vx), fabs(vy))), ux = vx / m, uy = vy / m;
        const double out = 82.0 + 24.0 * k, along = (double)(fx_hash(wx, wy, 4201u) % 41) - 20.0;

        if (t >= 0 && t < steps)
        {
            DUST_PIECE(SPR_BEXP, BX_DUST_S + stage, x + ux * out - uy * along, y + uy * out + ux * along, 22.0 + 26.0 * k);
        }
        return t < steps;
    }
    // a tower is several cells: they come down as one, outward from its middle
    for (dy = -1; dy <= 1; dy++)
    {
        for (dx = -1; dx <= 1; dx++)
        {
            if (tower_down_at(cx + dx, cy + dy))
            {
                mx += dx;
                my += dy;
                n++;
            }
        }
    }
    if (n == 0)
    {
        return 0;                       // it stands again
    }
    if (t >= 0 && t < steps)
    {
        static const int pale[4] = { FX_PALE_S, FX_PALE_L, BX_PALE_HALF, BX_PALE_QUARTER };
        const double out = 80.0 + 50.0 * (1.0 - (1.0 - k) * (1.0 - k));

        DUST_PIECE(stage < 2 ? SPR_MISL : SPR_BEXP, pale[stage], x, y, 24.0 + 40.0 * k);       // on the top, sinking with it
        for (i = 0; i < 4; i++)
        {
            if (!tower_down_at(cx + side[i][0], cy + side[i][1]))
            {
                DUST_PIECE(SPR_BEXP, BX_DUST_S + stage, x + side[i][0] * out, y + side[i][1] * out, 26.0 + 30.0 * k);
            }
        }
    }
    for (i = 0; i < 3; i++)                 // chunks from the top
    {
        const unsigned h = fx_hash(wx, wy, 4300u + (unsigned)i);
        const long fall = 20 + (long)(h % 9), c = age - (long)((h >> 5) % 16);

        if (c >= 0 && c < fall)
        {
            const double p = (double)c / (double)fall, r = 96.0 + 80.0 * p;
            const double a = (n > 1 ? atan2(-my, -mx) : 2.0 * M_PI * i / 3.0) + ((double)((h >> 9) % 80) - 40.0) * M_PI / 180.0;

            DUST_PIECE(SPR_BEXP, BX_CHUNK_TOWER + (i & 1), x + r * cos(a), y + r * sin(a), 6.0 + (POV_H_TOWER - 6.0) * (1.0 - p * p));
        }
    }
#undef DUST_PIECE
    return age < POV_TOWER_DUST_STEPS + 4;
}

static void blast_update(void)
{
    int k, i, used = 0, kept = 0;

    for (k = 0; k < POV_BLASTS; k++)
    {
        blast_t *b = &s_blasts[k];

        if (!b->used)
        {
            continue;
        }
        fx_unlink(b->piece, POV_BLAST_PIECES);
        if ((long)(s_step - b->start) >= POV_BLAST_STEPS)
        {
            b->used = 0;
        }
        else if ((long)(s_step - b->start) >= 0)
        {
            blast_draw(b, (long)(s_step - b->start));
        }
    }
    fx_unlink(s_dust, POV_DUST_PIECES);
    if (s_fall_new_n > 0)
    {
        dust_take();
    }
    for (i = 0; i < s_falls_n; i++)
    {
        if (dust_draw(&s_falls[i], (long)(s_step - s_falls[i].start), &used))
        {
            s_falls[kept++] = s_falls[i];
        }
    }
    s_falls_n = kept;
    s_dust_hold = 0;
}

// The window is cut out anew (`origin`), by so many cells: what explodes, falls or flies keeps its place in the world.
// What lies outside now is over.
static void blast_shift(int dx, int dy)
{
    const double end = POV_ORIGIN + (double)POVC_GRID * POV_CELL_SIZE;
    int k, kept = 0;

    if (s_fall_new_n > 0)
    {
        dust_take();                    // noted by the lines before, in the old window
    }
    for (k = 0; k < POV_BLASTS; k++)
    {
        blast_t *b = &s_blasts[k];

        b->x += dx * (double)POV_CELL_SIZE;
        b->y += dy * (double)POV_CELL_SIZE;
        if (b->used && (b->x < POV_ORIGIN || b->x >= end || b->y < POV_ORIGIN || b->y >= end))
        {
            fx_unlink(b->piece, POV_BLAST_PIECES);
            b->used = 0;
        }
    }
    for (k = 0; k < s_falls_n; k++)
    {
        const int cx = s_falls[k].cell % POVC_GRID + dx, cy = s_falls[k].cell / POVC_GRID + dy;

        if (cx >= 0 && cx < POVC_GRID && cy >= 0 && cy < POVC_GRID)
        {
            s_falls[kept] = s_falls[k];
            s_falls[kept++].cell = cy * POVC_GRID + cx;
        }
    }
    s_falls_n = kept;
    for (k = 0; k < POVC_MAX_THINGS; k++)
    {
        s_things[k].fly_x += dx * POV_CELL_SIZE * FRACUNIT;
        s_things[k].fly_y += dy * POV_CELL_SIZE * FRACUNIT;
    }
}

// Another field is shown: what explodes or falls was somewhere else.
static void blast_clear(void)
{
    int k;

    for (k = 0; k < POV_BLASTS; k++)
    {
        fx_unlink(s_blasts[k].piece, POV_BLAST_PIECES);
        s_blasts[k].used = 0;
    }
    fx_unlink(s_dust, POV_DUST_PIECES);
    s_falls_n = 0;
    memset(s_fall_new, 0, sizeof(s_fall_new));
    s_fall_new_n = 0;
}

// Is a picture due because of the flare, a comet, an explosion or dust (live mode)?
static int effects_changed(void)
{
    int k;

    if (s_flare_cur != s_flare_target || (s_flare_level > 0 && flare_pulse(s_step) != flare_pulse(s_drawn_step_effects)))
    {
        return 1;
    }
    for (k = 0; k < POV_COMETS; k++)
    {
        if (s_comets[k].used)
        {
            return 1;
        }
    }
    for (k = 0; k < POV_BLASTS; k++)
    {
        if (s_blasts[k].used)
        {
            return 1;
        }
    }
    if (s_falls_n > 0 || s_fall_new_n > 0)
    {
        return 1;
    }
    return s_plague_n > 0 && (int)(s_step / POV_PLAGUE_BEAT) != (int)(s_drawn_step_effects / POV_PLAGUE_BEAT);
}

// The clock of the effects at each frame: the flare's ramp, the plague's creeping, the comets.
static void effects_update(void)
{
    if (!POV_EFFECTS_ON)
    {
        return;
    }
    flare_update();
    if (s_plague_n > 0 && (int)((s_step / POV_PLAGUE_BEAT) % 3) != s_plague_phase)
    {
        int i;

        s_plague_phase = (int)((s_step / POV_PLAGUE_BEAT) % 3);
        for (i = 0; i < POVC_CELLS; i++)
        {
            if (s_plague[i])
            {
                set_look(i, s_look_of[i]);
            }
        }
    }
    comet_update();
    blast_update();
    s_drawn_step_effects = s_step;
}

// The shadow's own colours (the theme's four indices for the ground in shadow) are those of the sun's shadow in the palette; by moonlight the
// shadow is weaker: the colour is mixed back towards the lit ground by the moon's lit share (at most POV_MOON_SHADOW of the sun's).
#define POV_MOON_SHADOW 0.6
static void shadow_palette(unsigned char *pal)
{
    int sh[4], gr[4], i, c;
    const pov_bodies_t *b = POV_SkyBodies();

    if (!b->on || !POV_ShadowEnabled() || !POV_ShadowPaletteIndices(sh, gr) || b->sun_el >= POV_SH_WALL_EL)
    {
        return;
    }
    if (b->moon_el < POV_SH_WALL_EL || b->moon_lit <= 0.05)
    {
        return;
    }
    for (i = 0; i < 4; i++)
    {
        for (c = 0; c < 3; c++)
        {
            const double k = POV_MOON_SHADOW * b->moon_lit;

            pal[3 * sh[i] + c] = (unsigned char)(pal[3 * gr[i] + c] * (1.0 - k) + pal[3 * sh[i] + c] * k + 0.5);
        }
    }
}

// The colours of the time of day (a theme with a sky): set the palette again.
static void sky_palette(void)
{
    unsigned char pal[768];

    if (!POV_SkyActive())
    {
        return;
    }
    POV_SkyPalette(POV_SkyMinute(), pal);
    shadow_palette(pal);
    pal_set(pal);
}


static void apply(const command_t *c)
{
    int i;

    switch (c->op)
    {
    case OP_CELL:
        set_kind(c->b * POVC_GRID + c->a, c->kind);
        break;
    case OP_ROW:
        for (i = 0; i < POVC_GRID; i++)
        {
            set_kind(c->a * POVC_GRID + i, c->row[i]);
        }
        break;
    case OP_THING:
        thing_place(c->a, c->kind, to_fixed_world(c->x), to_fixed_world(c->y), to_bam(c->angle), c->z);
        break;
    case OP_GONE:
        if (s_things[c->a].used)
        {
            thing_unlink(&s_things[c->a]);
            s_things[c->a].used = 0;
            s_dirty = 1;
        }
        break;
    case OP_SHOT:
    {
        pov_thing_t *t = &s_things[c->a];
        const motion_t motion = s_thing_kind[t->kind].motion;

        if (motion == MOTION_FLIER || motion == MOTION_WALKER)
        {
            t->pose = POSE_SHOT;                    // marauder: fire, bird: attack (thing_look)
            t->pose_until = fight_now() + POV_FIRE_STEPS;
        }
        if (strcmp(s_thing_kind[t->kind].name, "marauder") == 0)
        {
            shot_make(t, c->angle, 1, POV_MUZZLE_MARAUDER_FWD, POV_MUZZLE_MARAUDER_H);
        }
        else if (strcmp(s_thing_kind[t->kind].name, "monster") == 0)
        {
            shot_make(t, c->angle, 0, POV_MUZZLE_MONSTER_FWD, POV_MUZZLE_MONSTER_H);
        }
        s_dirty = 1;
        break;
    }
    case OP_HIT:
    {
        pov_thing_t *t = &s_things[c->a];

        if (s_thing_kind[t->kind].motion == MOTION_WALKER)
        {
            t->pose = POSE_HIT;
            t->pose_until = fight_now() + POV_HIT_STEPS;
        }
        s_dirty = 1;
        break;
    }
    case OP_CAM:
        camera_place(to_fixed_world(c->x), to_fixed_world(c->y), to_bam(c->angle), c->z);
        break;
    case OP_HUD:
    {
        hud_text_t t;

        memcpy(t.cp, c->cp, sizeof(t.cp));
        t.n = c->ncp;
        hud_set(c->a, &t);
        break;
    }
    case OP_HUD_ROWS:
        s_hud_rows = c->a;
        s_dirty = 1;
        break;
    case OP_HUD_COLOURS:
        s_hud_fg = (unsigned int)c->a;
        s_hud_bg = (unsigned int)c->b;
        s_dirty = 1;
        break;
    case OP_LIGHT:
        for (i = 0; i < numsectors; i++)
        {
            sectors[i].lightlevel = (short)c->a;
        }
        s_dirty = 1;
        break;
    case OP_NEXT:
        s_pending += (unsigned long)c->a;
        break;
    case OP_SIZE:
        POV_ControlRequestSize(c->a, c->b);
        break;
    case OP_ORIGIN:
        if (POV_EFFECTS_ON)
        {
            const int dx = s_origin_x - c->a, dy = s_origin_y - c->b;

            // (a field without a rim comes round at its side: such a jump leaves the window)
            blast_shift(abs(dx) < POVC_GRID ? dx : POVC_GRID, abs(dy) < POVC_GRID ? dy : POVC_GRID);
        }
        s_origin_x = c->a;
        s_origin_y = c->b;
        if (POV_SkyActive())
        {
            POV_SkySetOrigin(c->a, c->b);
            s_dirty = 1;
        }
        while (s_moving_n > 0)
        {
            rise_finish(s_moving[0]);       // a reset window: the heights stand at once
        }
        snap_open();
        for (i = 0; i < POVC_CELLS; i++)
        {
            s_lift[i] = 0;                  // the shafts' floors are not known in a window set anew: the bridge sends `shaft` again
        }
        for (i = 0; i < POVC_CELLS; i++)
        {
            cover_refresh(i);               // the rim lies elsewhere in the window
            settle(i, 1);
        }
        for (i = 0; i < POVC_CELLS; i++)
        {
            set_look(i, s_kind_of[i]);      // the variants follow the world position
        }
        break;
    case OP_DAYTIME:
        if (POV_SkyActive())
        {
            POV_SkySetMinute(c->a);
            sky_palette();
            s_dirty = 1;
        }
        break;
    case OP_CLOCK:
        POV_SkySetClock(c->x);
        sky_palette();
        s_dirty = 1;
        break;
    case OP_PLACE:
        POV_SkySetPlace(c->x, c->y);
        sky_palette();
        s_dirty = 1;
        break;
    case OP_SHADOWS:                        // (the line is only parsed in a build with shadows)
        POV_ShadowSetEnabled(c->a);
        sky_palette();
        s_dirty = 1;
        break;
    case OP_CLOUDS:
        if (POV_SkyActive())
        {
            POV_SkySetCloudBase(c->a * 1000.0);
            s_dirty = 1;
        }
        break;
    case OP_PLAGUE:
    {
        const int cell = c->b * POVC_GRID + c->a;

        if (s_plague[cell] != c->kind)
        {
            s_plague_n += (c->kind != 0) - (s_plague[cell] != 0);
            if (s_plague[cell] == 0 && s_plague_n == 1)
            {
                s_plague_phase = (int)((s_step / POV_PLAGUE_BEAT) % 3);
            }
            s_plague[cell] = (unsigned char)c->kind;
            set_look(cell, s_look_of[cell]);
            s_dirty = 1;
        }
        break;
    }
    case OP_FLARE:
        s_flare_target = c->a;
        s_dirty = 1;
        break;
    case OP_COMET:
        comet_set(c);
        break;
    case OP_BLAST:
        blast_set((double)to_fixed_world(c->x) / FRACUNIT, (double)to_fixed_world(c->y) / FRACUNIT, c->a);
        break;
    case OP_THROW:
    {
        pov_thing_t *t = &s_things[c->a];

        if (s_theme_on)
        {
            t->fly_x = to_fixed_world(c->x);
            t->fly_y = to_fixed_world(c->y);
            t->fly_z = body_floor(R_PointInSubsector(t->fly_x, t->fly_y)->sector) + POV_THROW_HAND * FRACUNIT;
            t->fly_t0 = fight_now();
            t->fly_len = POV_MS_STEPS((unsigned long)c->b);
            s_dirty = 1;
        }
        break;
    }
    case OP_SHAFT:
        shaft_line(c->b * POVC_GRID + c->a, c->w[0]);
        break;
    case OP_WORLD:
        s_world_dim = c->b;
        if (POV_FALL_ON && (memcmp(s_world_at, c->w, sizeof(s_world_at)) != 0))
        {
            // another field is shown: the camera's height there stands at once (the next `cam`)
            memcpy(s_world_at, c->w, sizeof(s_world_at));
            s_cam_hold = 1;
            if (POV_EFFECTS_ON)
            {
                blast_clear();
                s_dust_hold = 1;
            }
        }
        for (i = 0; i < POVC_CELLS; i++)
        {
            cover_refresh(i);               // where the rim lies has changed: so has the back of every recess
        }
        for (i = 0; i < POVC_CELLS; i++)
        {
            set_look(i, s_look_of[i]);
        }
        if (POV_SkyActive())
        {
            POV_SkySetWorld(c->w[0], c->w[1], c->w[2], c->w[3], c->b);
            s_dirty = 1;
        }
        break;
    case OP_CUBE:
        if (POV_SkyActive())
        {
            POV_SkyCube(c->a, c->w[0], c->w[1], c->w[2], c->w[3]);
            s_dirty = 1;
        }
        break;
    case OP_NOCUBE:
        if (POV_SkyActive())
        {
            POV_SkyNoCube(c->a);
            s_dirty = 1;
        }
        break;
    case OP_BELOW_ROW:
        memcpy(&s_below_kind[c->lvl][c->a * POVC_GRID], c->row, POVC_GRID);
        s_below_known[c->lvl] = 1;
        s_dirty = 1;
        break;
    case OP_BELOW_CELL:
        s_below_kind[c->lvl][c->b * POVC_GRID + c->a] = (unsigned char)c->kind;
        s_below_known[c->lvl] = 1;
        s_dirty = 1;
        break;
    case OP_BELOW_THING:
        s_below_thing[c->lvl][c->a].used = 1;
        s_below_thing[c->lvl][c->a].kind = (unsigned char)c->kind;
        s_below_thing[c->lvl][c->a].x = to_fixed_world(c->x);
        s_below_thing[c->lvl][c->a].y = to_fixed_world(c->y);
        s_below_thing[c->lvl][c->a].angle = to_bam(c->angle);
        s_below_known[c->lvl] = 1;
        s_dirty = 1;
        break;
    case OP_BELOW_GONE:
        s_below_thing[c->lvl][c->a].used = 0;
        s_below_known[c->lvl] = 1;
        s_dirty = 1;
        break;
    case OP_BELOW_CLEAR:
        memset(s_below_kind[c->lvl], K_EMPTY, POVC_CELLS);
        memset(s_below_thing[c->lvl], 0, sizeof(s_below_thing[c->lvl]));
        s_below_known[c->lvl] = 0;
        s_dirty = 1;
        break;
    case OP_QUIT:
        s_quit = 1;
        break;
    }
}

// ---------------------------------------------------------------------------------------
// Line assembly from the platform's bytes
// ---------------------------------------------------------------------------------------
static unsigned char s_rbuf[4096];
static int s_rpos = 0;
static int s_rlen = 0;
static int s_eof = 0;
static unsigned char s_line[POVC_MAX_LINE];
static size_t s_line_len = 0;
static int s_overlong = 0;

enum { LINE_NONE, LINE_READY, LINE_EOF };

// Fills s_line / s_line_len / s_overlong. A line longer than POVC_MAX_LINE keeps only its
// first bytes and is flagged: the caller rejects it whole.
static int next_line(int wait)
{
    for (;;)
    {
        while (s_rpos < s_rlen)
        {
            unsigned char ch = s_rbuf[s_rpos++];

            if (ch == '\n')
            {
                return LINE_READY;
            }
            if (s_line_len < POVC_MAX_LINE)
            {
                s_line[s_line_len++] = ch;
            }
            else
            {
                s_overlong = 1;
            }
        }
        if (s_eof)
        {
            // a last line without a newline still counts
            return (s_line_len > 0 || s_overlong) ? LINE_READY : LINE_EOF;
        }
        {
            int n = DG_ControlRead(s_rbuf, (int)sizeof(s_rbuf), wait);

            if (n < 0)
            {
                s_eof = 1;
                continue;
            }
            if (n == 0)
            {
                return LINE_NONE;
            }
            s_rpos = 0;
            s_rlen = n;
        }
    }
}

static void handle_line(void)
{
    command_t cmd;
    const char *err;

    s_lines++;
    err = s_overlong ? "line too long" : parse_line(s_line, s_line_len, &cmd);
    s_line_len = 0;
    s_overlong = 0;
    if (err != NULL)
    {
        s_rejected++;
        if (s_rejected <= POVC_MAX_MSGS)
        {
            fprintf(stderr, "control: line %lu rejected: %s\n", s_lines, err);
        }
        return;
    }
    apply(&cmd);
}

// Reads lines until a frame is due (`next`), `quit` or end of input. In blocking mode the read
// waits, so the result only depends on the input; in live mode it stops when nothing is there.
static void pump(void)
{
    while (s_pending == 0 && !s_quit)
    {
        int r = next_line(!s_live);

        if (r == LINE_NONE)
        {
            return;
        }
        if (r == LINE_EOF)
        {
            s_input_done = 1;
            return;
        }
        handle_line();
    }
}

// ---------------------------------------------------------------------------------------
// Start and frame
// ---------------------------------------------------------------------------------------
extern gameaction_t gameaction;

static int level_loaded(void)
{
    return gamestate == GS_LEVEL && gameaction == ga_nothing && gametic > 0
           && players[consoleplayer].mo != NULL;
}

// ---------------------------------------------------------------------------------------
// Theme (see COSMERGON.md, "Themes"). A PWAD with a POVTHEME lump:
//   bytes 0..3 "POVT", 4 version (1), 5 outline on (0/1), 6 outline colour index, 7 light level
//   of all sectors (it fixes which COLORMAP row belongs to which distance, tools/make_theme.py),
//   8..263 class per colour index,
//   264..519 rank per colour index. An outline pixel is set on the pixel of lower rank where two
//   neighbours have different classes (equal rank: the lower class); pixels of one wall plane
//   (pov_wall_id) count as one surface even where colour indices differ.
// ---------------------------------------------------------------------------------------
#define THEME_LUMP_SIZE 520

extern int pov_gamma_off;      // i_video.c
static int s_outline_on = 0;
static unsigned char s_outline_index = 0;
static unsigned char s_outline_of[256];    // per colour index: the index of a line drawn on a point of it (haze, POVFOG)
static unsigned char s_is_outline[256];    // 1 for every index a line can have
static unsigned char s_class[256];
static unsigned char s_rank[256];
static unsigned char *s_shot = NULL;       // copy of the picture the outline is derived from
static unsigned short s_veil[POV_MAX_W * POV_MAX_H];   // under the bunk's field: 1 + the colour that was there ("The bunk's field")
static int s_ink_on = 0;                   // lump POVINK: the strokes are thinned on the picture (ink_pass)
static unsigned char s_ink_repl[256];      // per colour index: what a thinned stroke point becomes (0: no stroke)
static unsigned char s_ink_floor[256];     // 1: a stroke on a floor

static void theme_init(void)
{
    int lump = W_CheckNumForName("POVTHEME");
    unsigned char *data;
    int i;

    s_theme_on = lump >= 0;
    if (!s_theme_on)
    {
        return;
    }
    if (W_LumpLength(lump) != THEME_LUMP_SIZE)
    {
        I_Error("pov-control: POVTHEME must be %d bytes, it has %d", THEME_LUMP_SIZE, W_LumpLength(lump));
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    if (memcmp(data, "POVT", 4) != 0 || data[4] != 1)
    {
        I_Error("pov-control: POVTHEME has the wrong magic or version");
    }
    pov_gamma_off = 1;
    s_outline_on = data[5] != 0;
    s_outline_index = data[6];
    memset(s_outline_of, s_outline_index, 256);
    memset(s_is_outline, 0, 256);
    s_is_outline[s_outline_index] = 1;
    for (i = 0; i < numsectors; i++)
    {
        sectors[i].lightlevel = data[7];
    }
    memcpy(s_class, data + 8, 256);
    memcpy(s_rank, data + 264, 256);
    if (s_outline_on)
    {
        static unsigned short idmem[POV_MAX_W * POV_MAX_H];
        static unsigned char shotmem[POV_MAX_W * POV_MAX_H];

        pov_idbuf = idmem;
        s_shot = shotmem;
    }
}

// The variants of a theme (lump POVX, optional; without it every kind has the one look named in s_kind):
//   0..3 "POVX", 4 version (1), 5 texel bits to the unit of the wall textures (0 or 1), 6 side of a
//   flat in bits (6 or 8), 7 flat texel bits to the unit (0..2);
//   then for the empty cell 16 slots of 4 flat names (8 bytes, zero padded; joint on west/south edge),
//   then for cell, wall, tower, own: 16 slots of 2 wall texture names (east/west, north/south)
//   followed by 16 flat names (the top face). A slot is picked from the world position of a cell
//   (set_kind); a theme repeats a look in several slots to make it more frequent.
#define POVX_LUMP_SIZE (8 + POV_SLOTS * 4 * 8 + 4 * (POV_SLOTS * 2 * 8 + POV_SLOTS * 8))

static short name_flat(const unsigned char *p)
{
    char buf[9];

    memcpy(buf, p, 8);
    buf[8] = '\0';
    return flat_num(buf);
}

static short name_tex(const unsigned char *p)
{
    char buf[9];

    memcpy(buf, p, 8);
    buf[8] = '\0';
    return tex_num(buf);
}

// The strokes of a theme (lump POVINK, optional): 0..3 "POVK", 4 version (1), 8..263 the index a thinned point of a
// stroke becomes (0: the index is no stroke), 264..519 1 for a stroke on a floor. See ink_pass.
#define POVINK_LUMP_SIZE 520

static void ink_init(void)
{
    int lump = W_CheckNumForName("POVINK");
    unsigned char *data;

    if (!s_theme_on || lump < 0)
    {
        return;
    }
    if (W_LumpLength(lump) != POVINK_LUMP_SIZE)
    {
        I_Error("pov-control: POVINK must be %d bytes, it has %d", POVINK_LUMP_SIZE, W_LumpLength(lump));
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    if (memcmp(data, "POVK", 4) != 0 || data[4] != 1)
    {
        I_Error("pov-control: POVINK has the wrong magic or version");
    }
    memcpy(s_ink_repl, data + 8, 256);
    memcpy(s_ink_floor, data + 264, 256);
    s_ink_on = 1;
}

// The haze of a theme (lump POVFOG, optional): 0..3 "POVF", 4 version (1), 6..7 the distance in units beyond which the
// field is one COLORMAP row further (flats and walls: pov_fog_j, pov_fog_scale), 8..263 per colour index the index of a
// line drawn on a point of it (a hazed navy on a hazed surface). See make_theme.py `povfog_lump`.
#define POVFOG_LUMP_SIZE 264

extern void R_InitLightTables(void);

static void fog_init(void)
{
    int lump = W_CheckNumForName("POVFOG");
    unsigned char *data;
    int i, units;

    if (!s_theme_on || lump < 0)
    {
        return;
    }
    if (W_LumpLength(lump) != POVFOG_LUMP_SIZE)
    {
        I_Error("pov-control: POVFOG must be %d bytes, it has %d", POVFOG_LUMP_SIZE, W_LumpLength(lump));
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    units = data[6] | (data[7] << 8);
    if (memcmp(data, "POVF", 4) != 0 || data[4] != 1 || units < 640)
    {
        I_Error("pov-control: POVFOG has the wrong magic, version or distance");
    }
    memcpy(s_outline_of, data + 8, 256);
    for (i = 0; i < 256; i++)
    {
        s_is_outline[s_outline_of[i]] = 1;
    }
    pov_fog_j = (units + 15) / 16 - 1;
    pov_fog_scale = (int)((160LL * 65536) / units);
    R_InitLightTables();          // the tables were built at start without the haze
}

// The rim ring (lump POVRING, optional): 0..3 "POVE", 4 version (1); then for ring, alcove, left half of a shaft portal and
// right half of it: 16 slots of 2 wall texture names (east/west, north/south). The top faces are the wall's. A theme without
// the lump shows the ring like a wall, one storey high.
#define POVRING_LUMP_SIZE (8 + 4 * POV_SLOTS * 2 * 8)

static void ring_variants(void)
{
    static const int kinds[4] = { K_RING, K_ALCOVE, K_SHAFT_LO, K_SHAFT_HI };
    int lump = W_CheckNumForName("POVRING");
    const unsigned char *data, *q;
    int k, s, e;

    for (k = 0; k < 4; k++)
    {
        for (s = 0; s < POV_SLOTS; s++)
        {
            s_texnum[kinds[k]][s][0] = s_texnum[K_WALL][s][0];
            s_texnum[kinds[k]][s][1] = s_texnum[K_WALL][s][1];
            for (e = 0; e < 4; e++)
            {
                s_flatnum[kinds[k]][s][e] = s_flatnum[K_WALL][s][e];
            }
        }
    }
    if (lump < 0)
    {
        return;
    }
    if (W_LumpLength(lump) != POVRING_LUMP_SIZE)
    {
        I_Error("pov-control: POVRING must be %d bytes, it has %d", POVRING_LUMP_SIZE, W_LumpLength(lump));
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    if (memcmp(data, "POVE", 4) != 0 || data[4] != 1)
    {
        I_Error("pov-control: POVRING has the wrong magic or version");
    }
    q = data + 8;
    for (k = 0; k < 4; k++)
    {
        for (s = 0; s < POV_SLOTS; s++, q += 16)
        {
            s_texnum[kinds[k]][s][0] = name_tex(q);
            s_texnum[kinds[k]][s][1] = name_tex(q + 8);
        }
    }
}

// The door has the wall textures and the flats of the empty cell (its gate is hung by set_look).
static void door_variants(void)
{
    int s, e;

    for (s = 0; s < POV_SLOTS; s++)
    {
        s_texnum[K_DOOR][s][0] = s_texnum[K_DOOR_OPEN][s][0] = s_texnum[K_EMPTY][s][0];
        s_texnum[K_DOOR][s][1] = s_texnum[K_DOOR_OPEN][s][1] = s_texnum[K_EMPTY][s][1];
        for (e = 0; e < 4; e++)
        {
            s_flatnum[K_DOOR][s][e] = s_flatnum[K_DOOR_OPEN][s][e] = s_flatnum[K_EMPTY][s][e];
        }
    }
}

// The hole has the wall textures of the empty cell, and no flat: its floor is the picture number numflats, which the renderer
// fills with a solid colour and marks (r_plane.c R_MapPlane).
static void hole_variants(void)
{
    int s, e;

    for (s = 0; s < POV_SLOTS; s++)
    {
        s_texnum[K_HOLE][s][0] = s_texnum[K_EMPTY][s][0];
        s_texnum[K_HOLE][s][1] = s_texnum[K_EMPTY][s][1];
        for (e = 0; e < 4; e++)
        {
            s_flatnum[K_HOLE][s][e] = (short)numflats;
        }
    }
}

// Rubble and the stump of a tower (lump POVRUB, optional): 0..3 "POVU", 4 version (1); then for rubble and tower_down: 16 slots
// of 3 names (8 bytes each): the wall texture of the east/west edge, of the north/south edge and the flat (the top face).
// The lower texture hangs from the top edge of the cell, which is POV_H_RUBBLE units high (its first rows are all that shows).
// A theme without the lump shows them like the wall and the tower, but low.
#define POVRUB_LUMP_SIZE (8 + 2 * POV_SLOTS * 3 * 8)

static void rubble_variants(void)
{
    static const int kinds[2] = { K_RUBBLE, K_TOWER_DOWN };
    static const int like[2] = { K_WALL, K_TOWER };
    int lump = W_CheckNumForName("POVRUB");
    const unsigned char *data, *q;
    int k, s, e;

    for (k = 0; k < 2; k++)
    {
        for (s = 0; s < POV_SLOTS; s++)
        {
            s_texnum[kinds[k]][s][0] = s_texnum[like[k]][s][0];
            s_texnum[kinds[k]][s][1] = s_texnum[like[k]][s][1];
            for (e = 0; e < 4; e++)
            {
                s_flatnum[kinds[k]][s][e] = s_flatnum[like[k]][s][e];
            }
        }
    }
    if (lump < 0)
    {
        return;
    }
    if (W_LumpLength(lump) != POVRUB_LUMP_SIZE)
    {
        I_Error("pov-control: POVRUB must be %d bytes, it has %d", POVRUB_LUMP_SIZE, W_LumpLength(lump));
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    if (memcmp(data, "POVU", 4) != 0 || data[4] != 1)
    {
        I_Error("pov-control: POVRUB has the wrong magic or version");
    }
    q = data + 8;
    for (k = 0; k < 2; k++)
    {
        for (s = 0; s < POV_SLOTS; s++, q += 24)
        {
            s_texnum[kinds[k]][s][0] = name_tex(q);
            s_texnum[kinds[k]][s][1] = name_tex(q + 8);
            for (e = 0; e < 4; e++)
            {
                s_flatnum[kinds[k]][s][e] = name_flat(q + 16);
            }
        }
    }
}

static void variants_init(void)
{
    int k, s, e;
    int lump = W_CheckNumForName("POVX");
    const int have_x = s_theme_on && lump >= 0;
    const unsigned char *data, *q;
    static const int order[4] = { K_CELL, K_WALL, K_TOWER, K_OWN };

    // one look per kind (the original, without a theme: byte for byte the old pictures); a theme with
    // variants only needs the plain faces of the empty cell here
    for (k = 0; k < K_COUNT; k++)
    {
        short fl = 0;
        short tx, ty;

        if (have_x && k != K_EMPTY)
        {
            continue;
        }
        tx = tex_num(s_theme_on ? s_kind[k].theme_x : s_kind[k].lower);
        ty = tex_num(s_theme_on ? s_kind[k].theme_y : s_kind[k].lower);
        if (!have_x)
        {
            fl = flat_num(s_kind[k].flat);
        }
        for (s = 0; s < POV_SLOTS; s++)
        {
            s_texnum[k][s][0] = tx;
            s_texnum[k][s][1] = ty;
            for (e = 0; e < 4; e++)
            {
                s_flatnum[k][s][e] = fl;
            }
        }
    }
    if (!have_x)
    {
        return;
    }
    if (W_LumpLength(lump) != POVX_LUMP_SIZE)
    {
        I_Error("pov-control: POVX must be %d bytes, it has %d", POVX_LUMP_SIZE, W_LumpLength(lump));
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    if (memcmp(data, "POVX", 4) != 0 || data[4] != 1 || data[5] > 1 || (data[6] != 6 && data[6] != 8) || data[7] > 2)
    {
        I_Error("pov-control: POVX has the wrong magic, version or geometry");
    }
    pov_tex_dshift = data[5];
    pov_flat_bits = data[6];
    pov_flat_dshift = data[7];
    q = data + 8;
    for (s = 0; s < POV_SLOTS; s++)
    {
        for (e = 0; e < 4; e++, q += 8)
        {
            s_flatnum[K_EMPTY][s][e] = name_flat(q);
        }
    }
    for (k = 0; k < 4; k++)
    {
        int kind = order[k];

        for (s = 0; s < POV_SLOTS; s++, q += 16)
        {
            s_texnum[kind][s][0] = name_tex(q);
            s_texnum[kind][s][1] = name_tex(q + 8);
        }
        for (s = 0; s < POV_SLOTS; s++, q += 8)
        {
            for (e = 0; e < 4; e++)
            {
                s_flatnum[kind][s][e] = name_flat(q);
            }
        }
    }
    ring_variants();
    rubble_variants();
}

static int is_edge(int p, int q)
{
    unsigned char a = s_shot[p], b = s_shot[q];
    int ia = pov_idbuf[p], ib = pov_idbuf[q];

    if (a == b && ia == ib)
    {
        return 0;       // the common case, and what the rules below give for it
    }
    if (ia != 0 && ib != 0 && ia != ib)
    {
        // two wall planes: the line goes on the one with the lower id (any fixed rule will do)
        return ia < ib;
    }
    if (s_class[a] == s_class[b])
    {
        return 0;
    }
    return s_rank[a] < s_rank[b] || (s_rank[a] == s_rank[b] && s_class[a] < s_class[b]);
}

// Width of the line in points: 1, or 2 from POV_OUTLINE_WIDE_FROM on (decided by looking at the
// samples, COSMERGON.md "Picture size"). At 320 points shown twice the line was 2 screen points.
#define POV_OUTLINE_WIDE_FROM 901
static int s_outline_width = 1;

// Strokes drawn into a texture are 1, 2 or 4 texels wide; a texel is up to several points near the viewer, so
// a stroke would be thicker than the outline. The thinning pass keeps of a stroke only `width` points (that of
// the outline, 1 or 2) and sets the others back to the colour under the stroke. Which edge it keeps follows the
// run lengths of a point (INK_CAP at most): a stroke that is longer across than up and down keeps its top rows,
// any other its left columns; where both runs are long (a crossing, a corner, a big block) a point is kept when
// either count is small. Floor strokes that run across the picture and are no thicker than the outline are
// dropped altogether (a joint across the view is thinner than a point row from some distance on and would come
// and go with every step of the camera; the whole run goes, judged by its thickest sampled point, so that no
// dashes are left): only strokes that run into the depth reach far. Only stroke indices are touched; the counts
// follow the picture as drawn, not the points already set back.
#define INK_CAP 24
static unsigned short s_ink_up[POV_MAX_W];

static int ink_at(const unsigned char *buf, int p)
{
    return s_ink_repl[buf[p]] != 0;
}

// Number of stroke points below (x, y) (up to `limit`), in the rows not yet visited.
static int ink_below(const unsigned char *buf, int x, int y, int w, int h, int limit)
{
    int k = 0;

    while (k < limit && y + 1 + k < h && ink_at(buf, (y + 1 + k) * w + x))
    {
        k++;
    }
    return k;
}

// Length of the run of stroke points that starts at x in this row (at most `limit`).
static int ink_run(const unsigned char *row, int x, int w, int limit)
{
    int n = 1;

    while (n < limit && x + n < w && ink_at(row, x + n))
    {
        n++;
    }
    return n;
}

// A floor stroke run that is across the view and no thicker than `width`: its thickest sampled point.
static int ink_run_is_sliver(int x, int y, int w, int h, int run, int width)
{
    int k;

    if (run < 3)
    {
        return 0;
    }
    for (k = 0; k < run; k += 4)
    {
        if (s_ink_up[x + k] + 1 + ink_below(I_VideoBuffer, x + k, y, w, h, width) > width)
        {
            return 0;
        }
    }
    return 1;
}

// A run of one or two stroke points on a floor with no stroke point in the rows above and below it (up_left: what
// the row above had at x - 1): a speck, which would only be noise far away.
static int ink_is_speck(int x, int y, int w, int h, int up_left, int run)
{
    int k;

    if (run > 2 || up_left || (x + run < w && s_ink_up[x + run]) || y + 1 >= h)
    {
        return 0;
    }
    for (k = -1; k <= run; k++)
    {
        if (x + k < 0 || x + k >= w)
        {
            continue;
        }
        if ((k >= 0 && k < run && s_ink_up[x + k]) || ink_at(I_VideoBuffer, (y + 1) * w + x + k))
        {
            return 0;
        }
    }
    return 1;
}

static int ink_keep(int up, int left, int vert, int horz, int width)
{
    if (vert >= INK_CAP && horz >= INK_CAP)
    {
        return up < width || left < width;
    }
    return vert < horz ? up < width : left < width;
}

static void ink_pass(void)
{
    const int w = pov_view_w, h = pov_view_h;
    const int width = w >= POV_OUTLINE_WIDE_FROM ? 2 : 1;
    int x, y;

    memset(s_ink_up, 0, sizeof(s_ink_up[0]) * (size_t)w);
    for (y = 0; y < h; y++)
    {
        unsigned char *row = I_VideoBuffer + (size_t)y * w;
        int left = 0, run = 0, sliver = 0, up_left = 0;

        for (x = 0; x < w; x++)
        {
            unsigned char v = row[x];
            unsigned char repl = s_ink_repl[v];
            int up = s_ink_up[x], vert, horz;

            if (repl == 0)
            {
                up_left = up;
                s_ink_up[x] = 0;
                left = 0;
                continue;
            }
            if (left == 0)
            {
                run = ink_run(row, x, w, 64);
                sliver = s_ink_floor[v] && (ink_run_is_sliver(x, y, w, h, run, width)
                                            || ink_is_speck(x, y, w, h, up_left, run));
            }
            vert = up + 1 + ink_below(I_VideoBuffer, x, y, w, h, INK_CAP);
            horz = left + ink_run(row, x, w, INK_CAP);
            if (sliver || !ink_keep(up, left, vert, horz, width))
            {
                row[x] = repl;
            }
            up_left = up;
            s_ink_up[x] = (unsigned short)(up < 60000 ? up + 1 : up);
            left++;
        }
    }
}

// Lines on the finished picture (8 bit, before the palette): one point, on the side of the
// lower rank, so a surface keeps its full area and the line sits outside of it. The picture is
// pov_view_w x pov_view_h bytes, tightly packed (stride = width, pov_stride).
static void outline_pass(void)
{
    static int line_points[POV_MAX_W * POV_MAX_H];      // the points set in the first pass
    static int grow_points[POV_MAX_W * POV_MAX_H];      // the points the second pass adds
    int x, y, k;
    int w = pov_view_w, h = pov_view_h;
    int lines = 0, grown = 0;

    memcpy(s_shot, I_VideoBuffer, (size_t)w * h);
    if (pov_veil_hits > 0)
    {
        // a point under the bunk's field has the class of what lies under it: the field adds no line of its own
        for (k = 0; k < w * h; k++)
        {
            if (s_veil[k] != 0)
            {
                s_shot[k] = (unsigned char)(s_veil[k] - 1);
            }
        }
    }
    for (y = 0; y < h; y++)
    {
        for (x = 0; x < w; x++)
        {
            int p = y * w + x;
            int hit = 0;

            if (x + 1 < w) hit |= is_edge(p, p + 1);
            if (x > 0) hit |= is_edge(p, p - 1);
            if (y + 1 < h) hit |= is_edge(p, p + w);
            if (y > 0) hit |= is_edge(p, p - w);
            if (hit)
            {
                I_VideoBuffer[p] = s_outline_of[s_shot[p]];
                line_points[lines++] = p;
            }
        }
    }
    if (s_outline_width < 2)
    {
        return;
    }
    // Second point: next to a line point, a point of the same surface as the line point's original.
    // Marked in pov_idbuf (bit 15; wall ids are small) and listed first, applied afterwards, so that
    // the line grows by exactly one point. The work follows the length of the lines, not the picture.
    for (k = 0; k < lines; k++)
    {
        int q = line_points[k];
        int qx = q % w, qy = q / w;
        int n[4], m = 0, i;

        if (qx + 1 < w) n[m++] = q + 1;
        if (qx > 0) n[m++] = q - 1;
        if (qy + 1 < h) n[m++] = q + w;
        if (qy > 0) n[m++] = q - w;
        for (i = 0; i < m; i++)
        {
            int p = n[i];

            if (!s_is_outline[I_VideoBuffer[p]] && !(pov_idbuf[p] & 0x8000)
                && s_class[s_shot[q]] == s_class[s_shot[p]])
            {
                pov_idbuf[p] |= 0x8000;
                grow_points[grown++] = p;
            }
        }
    }
    for (k = 0; k < grown; k++)
    {
        I_VideoBuffer[grow_points[k]] = s_outline_of[s_shot[grow_points[k]]];
    }
}

static void field_init(void);

static void init_world(void)
{
    int i, d;
    mobj_t *mo;

    if (numsectors != POVC_CELLS || numsubsectors != POVC_CELLS)
    {
        I_Error("pov-control: the map must be the 48 x 48 grid map (sectors %d, subsectors %d)",
                numsectors, numsubsectors);
    }
    for (i = 0; i < POVC_CELLS; i++)
    {
        for (d = 0; d < 4; d++)
        {
            s_facing[i][d] = -1;
        }
    }
    for (i = 0; i < numlines; i++)
    {
        line_t *line = &lines[i];
        int s0, s1, delta;

        if (line->sidenum[1] == -1)
        {
            continue;
        }
        s0 = (int)(sides[line->sidenum[0]].sector - sectors);
        s1 = (int)(sides[line->sidenum[1]].sector - sectors);
        delta = s1 - s0;
        d = delta == 1 ? 0 : delta == -1 ? 1 : delta == POVC_GRID ? 2 : delta == -POVC_GRID ? 3 : -1;
        if (d < 0 || neighbour(s0, d) != s1)
        {
            I_Error("pov-control: line %d joins sectors %d and %d, not neighbours of the grid", i, s0, s1);
        }
        s_facing[s0][d] = line->sidenum[0];
        s_facing[s1][opposite(d)] = line->sidenum[1];
    }
    for (i = 0; i < POVC_CELLS; i++)
    {
        subsector_t *ss;

        for (d = 0; d < 4; d++)
        {
            if (neighbour(i, d) >= 0 && s_facing[i][d] < 0)
            {
                I_Error("pov-control: cell %d has no sidedef towards direction %d", i, d);
            }
        }
        // the cell centre must lie in the subsector of the same number (index = y * 48 + x)
        ss = R_PointInSubsector(to_fixed_world(i % POVC_GRID + 0.5), to_fixed_world(i / POVC_GRID + 0.5));
        if (ss->sector != &sectors[i] || (int)(ss - subsectors) != i)
        {
            I_Error("pov-control: cell %d is not sector/subsector %d", i, i);
        }
    }
    hole_edge_from_command_line();
    theme_init();
    ink_init();
    field_init();
    variants_init();
    hole_variants();
    door_variants();
    fog_init();
    POV_SkyLoad();
    POV_ShadowLoad();
    // Whatever pattern the map was generated with: start with everything empty.
    for (i = 0; i < POVC_CELLS; i++)
    {
        s_moving_at[i] = -1;
        s_covering[i] = -1;
        s_open[i] = -1;
    }
    s_ceil_flat = s_flatnum[K_WALL][0][0];
    for (i = 0; i < POVC_CELLS; i++)
    {
        set_kind_now(i, K_EMPTY);
    }
    rise_from_command_line();
    s_trace = getenv("POV_RISE_TRACE") != NULL;
    snap_open();
    s_clock_ms = (unsigned)I_GetTimeMS();

    // The player: keeps no sector link (never drawn), no blockmap link, never moves by itself.
    mo = players[consoleplayer].mo;
    P_UnsetThingPosition(mo);
    mo->flags |= MF_NOSECTOR | MF_NOBLOCKMAP;
    mo->momx = mo->momy = mo->momz = 0;
    P_SetThingPosition(mo);
    camera_place(to_fixed_world(POVC_GRID / 2.0 + 0.5), to_fixed_world(POVC_GRID / 2.0 + 0.5), 0, 0);
    players[consoleplayer].extralight = 0;
    players[consoleplayer].fixedcolormap = 0;

    // Full picture 3D view, no status bar. The palette is set once (nothing else does it here).
    size_from_command_line();
    R_SetViewSize(11, 0);
    if (POV_SkyActive())
    {
        sky_palette();
    }
    else
    {
        pal_set(W_CacheLumpName("PLAYPAL", PU_CACHE));
    }
    s_live_t0 = I_GetTimeMS();
    s_dirty = 1;        // live mode: the first picture is drawn without waiting for a line
    s_ready = 1;
}

void R_ExecuteSetViewSize(void);

// ---------------------------------------------------------------------------------------
// Holes and the levels below (COSMERGON.md). The viewer's level is drawn as always; the floor of a hole is a solid fill that
// the renderer marks (pov_hole_mask). For k = 1, 2, ... the same 48 x 48 sectors take the kinds of level k, lowered by k storeys,
// the picture is drawn again from the same eye, and only the points still marked are taken from it. Everything the passes
// change is saved before and put back exactly after.
// ---------------------------------------------------------------------------------------
static unsigned char s_mask[POV_MAX_W * POV_MAX_H];         // the points still to be filled
static unsigned char s_mask_new[POV_MAX_W * POV_MAX_H];     // the hole points of the level that is drawn now
static unsigned char s_front[POV_MAX_W * POV_MAX_H];        // the picture put together so far
static unsigned short s_front_id[POV_MAX_W * POV_MAX_H];    // its id buffer (outline), k << 8 added to the ids of level k

static struct
{
    fixed_t floor, ceiling;
    short   floorpic, ceilingpic;
} s_sector_save[POVC_CELLS];
static short s_side_save[POVC_CELLS][4][2];                 // bottom and top texture of the sidedef facing each way
static mobj_t *s_head_save[POVC_CELLS];                     // the thing list of each sector
static mobj_t s_below_mo[POVC_MAX_THINGS];
static unsigned char s_below_linked[POVC_MAX_THINGS];

static int mask_any(const unsigned char *m, size_t n)
{
    size_t i = 0;

    for (; i + 8 <= n; i += 8)
    {
        uint64_t v;

        memcpy(&v, m + i, 8);
        if (v != 0)
        {
            return 1;
        }
    }
    for (; i < n; i++)
    {
        if (m[i])
        {
            return 1;
        }
    }
    return 0;
}

static void below_save(void)
{
    int c, d;

    for (c = 0; c < POVC_CELLS; c++)
    {
        s_sector_save[c].floor = sectors[c].floorheight;
        s_sector_save[c].ceiling = sectors[c].ceilingheight;
        s_sector_save[c].floorpic = sectors[c].floorpic;
        s_sector_save[c].ceilingpic = sectors[c].ceilingpic;
        s_head_save[c] = sectors[c].thinglist;
        for (d = 0; d < 4; d++)
        {
            if (s_facing[c][d] >= 0)
            {
                s_side_save[c][d][0] = sides[s_facing[c][d]].bottomtexture;
                s_side_save[c][d][1] = sides[s_facing[c][d]].toptexture;
            }
        }
    }
}

static void below_restore(void)
{
    int c, d;

    for (c = 0; c < POVC_CELLS; c++)
    {
        sectors[c].floorheight = s_sector_save[c].floor;
        sectors[c].ceilingheight = s_sector_save[c].ceiling;
        sectors[c].floorpic = s_sector_save[c].floorpic;
        sectors[c].ceilingpic = s_sector_save[c].ceilingpic;
        sectors[c].thinglist = s_head_save[c];
        for (d = 0; d < 4; d++)
        {
            if (s_facing[c][d] >= 0)
            {
                sides[s_facing[c][d]].bottomtexture = s_side_save[c][d][0];
                sides[s_facing[c][d]].toptexture = s_side_save[c][d][1];
            }
        }
    }
}

// The sectors and sidedefs take level k: the same choice of looks as set_look, with k in the salt so that the levels differ;
// heights lowered by k storeys; a recess kind looks like the rim (a level has no shafts); the ceiling is the dark fill, high.
static void below_level_set(int k)
{
    const fixed_t drop = (fixed_t)k * POV_CELL_SIZE * FRACUNIT;
    const unsigned salt = (unsigned)k * 128;
    int cell, d, id;

    for (cell = 0; cell < POVC_CELLS; cell++)
    {
        const int wx = s_origin_x + cell % POVC_GRID;
        const int wy = s_origin_y + cell / POVC_GRID;
        int kind = s_below_kind[k][cell];
        sector_t *sector = &sectors[cell];

        if (is_recess(kind))
        {
            kind = K_RING;
        }
        sector->floorheight = (fixed_t)kind_height(kind, wx, wy) * FRACUNIT - drop;
        sector->ceilingheight = POV_CEIL_SKY * FRACUNIT;
        sector->ceilingpic = (short)numflats;
        sector->floorpic = s_flatnum[kind][cell_hash(wx, wy, (unsigned)kind * 8 + 7 + salt) >> 8 & (POV_SLOTS - 1)]
                                    [kind == K_EMPTY ? ground_edges(wx, wy) : 0];
        for (d = 0; d < 4; d++)
        {
            const int other = neighbour(cell, d);

            if (other >= 0)
            {
                const unsigned slot = cell_hash(wx, wy, (unsigned)kind * 8 + (unsigned)d + salt) >> 8 & (POV_SLOTS - 1);
                short tex = s_texnum[kind][slot][d >> 1];

                if (s_edge_depth > 0 && s_below_kind[k][other] == K_HOLE && is_ground_kind(kind))
                {
                    tex = edge_break_tex(s_origin_x + other % POVC_GRID, s_origin_y + other / POVC_GRID, opposite(d));
                }
                sides[s_facing[other][opposite(d)]].bottomtexture = tex;
                sides[s_facing[other][opposite(d)]].toptexture = tex;
            }
        }
        sector->thinglist = NULL;
    }
    // the things of level k stand in the sector lists for this pass (the viewer's own stay where they are, out of the lists)
    for (id = 0; id < POVC_MAX_THINGS; id++)
    {
        const below_thing_t *t = &s_below_thing[k][id];
        mobj_t *mo = &s_below_mo[id];

        s_below_linked[id] = t->used;
        if (!t->used)
        {
            continue;
        }
        memset(mo, 0, sizeof(*mo));
        mo->x = t->x;
        mo->y = t->y;
        mo->angle = t->angle;
        mo->sprite = s_thing_kind[t->kind].sprite;
        mo->frame = s_thing_kind[t->kind].frame;
        mo->flags = MF_NOBLOCKMAP;
        P_SetThingPosition(mo);
        mo->z = mo->subsector->sector->floorheight + s_thing_kind[t->kind].lift * FRACUNIT;
    }
}

static void below_things_unlink(void)
{
    int id;

    for (id = 0; id < POVC_MAX_THINGS; id++)
    {
        if (s_below_linked[id])
        {
            P_UnsetThingPosition(&s_below_mo[id]);
            s_below_linked[id] = 0;
        }
    }
}

static void below_passes(void)
{
    const size_t points = (size_t)pov_view_w * pov_view_h;
    size_t p;
    int k;

    if (!mask_any(s_mask, points))
    {
        memset(s_mask, 0, points);
        return;
    }
    memcpy(s_front, I_VideoBuffer, points);
    if (pov_idbuf != NULL)
    {
        memcpy(s_front_id, pov_idbuf, points * sizeof(*pov_idbuf));
    }
    below_save();
    for (k = 1; k <= POVC_BELOW_MAX && s_below_known[k] && mask_any(s_mask, points); k++)
    {
        below_level_set(k);
        memset(s_mask_new, 0, points);
        pov_hole_mask = s_mask_new;
        pov_hole_hits = 0;
        if (s_outline_on)
        {
            memset(pov_idbuf, 0, points * sizeof(*pov_idbuf));
            memset(I_VideoBuffer, s_outline_index, points);
        }
        R_RenderPlayerView(&players[consoleplayer]);
        below_things_unlink();
        for (p = 0; p < points; p++)
        {
            if (s_mask[p])
            {
                s_front[p] = I_VideoBuffer[p];
                if (pov_idbuf != NULL)
                {
                    s_front_id[p] = pov_idbuf[p] ? (unsigned short)(pov_idbuf[p] + (k << 8)) : 0;
                }
                s_mask[p] = s_mask_new[p];
            }
        }
    }
    below_restore();
    memcpy(I_VideoBuffer, s_front, points);
    if (pov_idbuf != NULL)
    {
        memcpy(pov_idbuf, s_front_id, points * sizeof(*pov_idbuf));
    }
    memset(s_mask, 0, points);
    memset(s_mask_new, 0, points);
}

// ---------------------------------------------------------------------------------------
// The bunk's field (COSMERGON.md, "The bunk's field"). A bunk (`alcove`) in which a marauder stands has a see-through
// crackling surface over its opening towards the field. "Occupied" is derived here from the things the bridge sends: the
// position of a thing of the kind `marauder` lies in the cell of the bunk. The surface is a middle texture of both sidedefs of
// the opening line, like the gate of a door, but drawn by R_DrawFieldColumn: mixed into the picture, not copied. Lump POVFIELD
// of a theme (optional): 0..3 "POVF", 4 version (1), 5 the number of pictures n (1..POV_FIELD_MAX), 6..7 reserved; 8..263 per
// colour index the weight of a texel of that index (0: none; 1..255 of 256: how much of it replaces what is under it), 264..519
// per colour index its shine (0: the colour is like tinted glass, as bright as what lies under it makes it; 255: a light, its
// colour as it is); then n names of 8 bytes, the textures of the pictures (they must be numbered one after the other: the
// engine knows the field by that range). A theme without the lump, or without a picture of it: no field, nothing else changes.
// ---------------------------------------------------------------------------------------
#define POV_FIELD_LUMP     "POVFIELD"
#define POV_FIELD_MAX      8
#define POV_FIELD_STEPS    5        // steps one picture is shown: 35 a second, 7 pictures a second
#define POVFIELD_LUMP_SIZE (8 + 256 + 256 + 8 * POV_FIELD_MAX)

static int s_field_n = 0;                           // pictures of the field; 0: no field
static unsigned char s_field_pal[768];              // the palette that is set (POV_FieldPalette)
static int s_field_stale = 1;                       // the mixing table does not belong to s_field_pal
static unsigned char s_field_shine[256];            // per texel index: 0 tinted glass .. 255 light (lump POVFIELD)
static unsigned short s_field_cur[POVC_CELLS];      // per bunk: 1 + the texture of its opening now, 0 none
static signed char s_field_dir[POVC_CELLS];         // and the direction of that opening

void POV_FieldPalette(const unsigned char *palette)
{
    memcpy(s_field_pal, palette, sizeof(s_field_pal));
    s_field_stale = 1;
}

static void field_init(void)
{
    const int lump = W_CheckNumForName(POV_FIELD_LUMP);
    const unsigned char *data;
    short first;
    int n, i;

    s_field_n = 0;
    pov_field_tex0 = -1;
    pov_field_texn = 0;
    memset(pov_field_alpha, 0, sizeof(pov_field_alpha));
    if (lump < 0 || !s_theme_on)
    {
        return;
    }
    if (W_LumpLength(lump) != POVFIELD_LUMP_SIZE)
    {
        I_Error("pov-control: POVFIELD must be %d bytes, it has %d", POVFIELD_LUMP_SIZE, W_LumpLength(lump));
    }
    data = W_CacheLumpNum(lump, PU_STATIC);
    n = data[5];
    if (memcmp(data, "POVF", 4) != 0 || data[4] != 1 || n < 1 || n > POV_FIELD_MAX)
    {
        I_Error("pov-control: POVFIELD has the wrong magic, version or number of pictures");
    }
    first = (short)R_CheckTextureNumForName((char *)(data + 8 + 512));
    for (i = 0; i < n; i++)
    {
        // a missing picture is not drawn, it never ends the view: no field
        if (first < 0 || R_CheckTextureNumForName((char *)(data + 8 + 512 + 8 * i)) != first + i)
        {
            return;
        }
    }
    memcpy(pov_field_alpha, data + 8, 256);
    memcpy(s_field_shine, data + 8 + 256, 256);
    pov_field_tex0 = first;
    pov_field_texn = n;
    s_field_n = n;
    memset(s_field_cur, 0, sizeof(s_field_cur));
    s_field_stale = 1;
}

// The mixing table for the palette that is set: for each texel index of the field and each colour under it, the palette index
// nearest to the mix (weights in 256ths; a texel of the full weight is itself: a light that covers). Not a colour a line is drawn
// in (the outline pass owns those), not a stroke of the thinning pass, not a colour a theme leaves unused (magenta). The cyans a
// theme keeps in its palette for the field are candidates like any other. Equal distances: the lower index.
static void field_table(void)
{
    int src, dst, k;

    for (src = 0; src < 256; src++)
    {
        const int a = pov_field_alpha[src];

        if (a == 0)
        {
            continue;
        }
        for (dst = 0; dst < 256; dst++)
        {
            int mix[3], best = -1;

            if (a == 255)
            {
                pov_field_tab[src][dst] = (unsigned char)src;
                continue;
            }
            long best_d = 0;

            // the colour the texel has over this ground: a light as it is, glass as bright as the ground makes it
            // (0.4 .. 1.2 of its colour by the ground's luminance), so a tint stays a tint on a dark and on a light ground
            const int lum = (2126 * s_field_pal[3 * dst] + 7152 * s_field_pal[3 * dst + 1] + 722 * s_field_pal[3 * dst + 2]) / 10000;
            const int glass = 102 + (205 * lum) / 255;                           // 256ths: 0.4 .. 1.2
            const int scale = (glass * (255 - s_field_shine[src]) + 256 * s_field_shine[src]) / 255;

            for (k = 0; k < 3; k++)
            {
                int colour = (s_field_pal[3 * src + k] * scale) >> 8;

                colour = colour > 255 ? 255 : colour;
                mix[k] = (s_field_pal[3 * dst + k] * (256 - a) + colour * a + 128) >> 8;
            }
            for (k = 0; k < 256; k++)
            {
                const unsigned char *c = s_field_pal + 3 * k;
                long d;
                int rm, dr, dg, db;

                if (s_is_outline[k] || (s_ink_on && s_ink_repl[k] != 0)
                    || (c[0] == 255 && c[1] == 0 && c[2] == 255))
                {
                    continue;
                }
                rm = (mix[0] + c[0]) / 2;
                dr = mix[0] - c[0];
                dg = mix[1] - c[1];
                db = mix[2] - c[2];
                d = (long)(512 + rm) * dr * dr + 1024L * dg * dg + (long)(767 - rm) * db * db;
                if (best < 0 || d < best_d)
                {
                    best = k;
                    best_d = d;
                }
            }
            pov_field_tab[src][dst] = (unsigned char)(best < 0 ? dst : best);
        }
    }
    s_field_stale = 0;
}

// The picture of the field a bunk shows at the clock: the pictures in turn, every bunk by its own offset (from its world position,
// so it keeps it when the window moves) so that they do not crackle in step.
static int field_picture(int cell)
{
    const int wx = s_origin_x + cell % POVC_GRID;
    const int wy = s_origin_y + cell / POVC_GRID;

    return (int)((s_step / POV_FIELD_STEPS + (cell_hash(wx, wy, 4711) >> 8)) % (unsigned)s_field_n);
}

static void field_hang(int cell, int d, int tex)
{
    const int other = neighbour(cell, d);
    int i;

    for (i = 0; i < 2; i++)
    {
        side_t *side = &sides[i == 0 ? s_facing[cell][d] : s_facing[other][opposite(d)]];

        side->midtexture = (short)tex;
        side->rowoffset = 0;        // the texture hangs from the lower ceiling (the bunk's, 70 units) and is as high
    }
}

// Whether the bunk may be in the picture (live mode: a picture is due only for a field one can see).
static int field_in_view(int cell)
{
    const mobj_t *cam = players[consoleplayer].mo;
    const double cx = -3072.0 + 128.0 * (cell % POVC_GRID) + 64.0;
    const double cy = -3072.0 + 128.0 * (cell / POVC_GRID) + 64.0;
    const double dx = cx - cam->x / 65536.0, dy = cy - cam->y / 65536.0;
    const double dist = sqrt(dx * dx + dy * dy);
    double off;

    if (dist <= 192.0)
    {
        return 1;
    }
    off = atan2(dy, dx) - (double)cam->angle * (2.0 * M_PI / 4294967296.0);
    off = fabs(remainder(off, 2.0 * M_PI));
    return off < (double)clipangle * (2.0 * M_PI / 4294967296.0) + asin(100.0 / dist);
}

// Hangs the field on the opening of every occupied bunk and takes it off the others, with the picture the clock says. Returns 1
// when a bunk that may be in view changed (a picture is due).
static int field_update(void)
{
    unsigned char occupied[POVC_CELLS];
    int cell, i, due = 0;

    if (s_field_n == 0)
    {
        return 0;
    }
    memset(occupied, 0, sizeof(occupied));
    for (i = 0; i < POVC_MAX_THINGS; i++)
    {
        const pov_thing_t *t = &s_things[i];

        if (t->used && t->linked && strcmp(s_thing_kind[t->kind].name, "marauder") == 0)
        {
            occupied[t->mo.subsector - subsectors] = 1;
        }
    }
    for (cell = 0; cell < POVC_CELLS; cell++)
    {
        int want = 0, d = -1;

        if (s_look_of[cell] == K_ALCOVE && occupied[cell] && s_open[cell] >= 0)
        {
            const int other = neighbour(cell, s_open[cell]);

            if (other >= 0 && s_look_of[other] == K_EMPTY)
            {
                d = s_open[cell];
                want = 1 + pov_field_tex0 + field_picture(cell);
            }
        }
        if (want != (int)s_field_cur[cell])
        {
            if (s_field_cur[cell])
            {
                field_hang(cell, s_field_dir[cell], 0);
            }
            if (want)
            {
                field_hang(cell, d, want - 1);
            }
            s_field_cur[cell] = (unsigned short)want;
            s_field_dir[cell] = (signed char)d;
            if (field_in_view(cell))
            {
                due = 1;
            }
        }
    }
    return due;
}

static unsigned long s_drawn_step = 0;   // the clock at the last frame

#ifndef POV_NO_SHADOWS
// The bodies that throw a shadow, per kind of thing: radius of the shadow's foot and height of the figure (units; COSMERGON.md, "Own figures",
// "Sizes": marauder 2.0 m, monster 3.25 m, bird 1.27 m, corpse 13 points, loot 19, bomb 26, mega_bomb 34, mine 15). The radius is the half width of
// the figure's silhouette on the ground, not the body's: marauder 1.5 m wide, monster 3.0 m from the side, bird 3.0 m of wing span (a capsule of
// the body's own radius, 19 and 29, made a blade of 4 points on the floor at grazing view).
static const struct { int radius, height; } s_thing_body[] = {
    { 24, 64 }, { 10, 19 }, { 46, 104 }, { 38, 41 }, { 28, 13 }, { 14, 26 }, { 19, 34 }, { 20, 15 },
};

// The shadows of this picture (the viewer's level only): the heights of the cells, then every thing as a cylinder.
static void shadow_prepare(void)
{
    static pov_sh_cell_t cells[POVC_CELLS];
    int c, id;

    if (!POV_ShadowEnabled() || !POV_SkyBodies()->on)
    {
        return;
    }
    for (c = 0; c < POVC_CELLS; c++)
    {
        const int fl = (int)(sectors[c].floorheight >> FRACBITS);
        const int covered = sectors[c].ceilingheight < POV_CEIL_SKY * FRACUNIT;

        cells[c].floor = (short)fl;
        cells[c].covered = (unsigned char)covered;
        cells[c].top = (short)(covered && fl < POV_H_RING ? POV_H_RING : fl);     // a roof stands as high as the rim
    }
    POV_ShadowBegin(cells);
    if (!pov_shadow_on)
    {
        return;
    }
    for (id = 0; id < POVC_MAX_THINGS; id++)
    {
        const pov_thing_t *t = &s_things[id];
        const sector_t *sec;
        double zb;

        if (!t->used || !t->linked)
        {
            continue;
        }
        sec = t->mo.subsector->sector;
        zb = (double)(t->mo.z - sec->floorheight) / FRACUNIT;
        if (zb < 0.0 || s_kind_of[sec - sectors] == K_HOLE)
        {
            continue;
        }
        POV_ShadowThing((double)t->mo.x / FRACUNIT, (double)t->mo.y / FRACUNIT, s_thing_body[t->kind].radius, zb,
                        zb + s_thing_body[t->kind].height, (int)(sec->floorheight >> FRACBITS));
    }
}
#else
#define shadow_prepare() ((void)0)
#endif

static void render_frame(void)
{
    if (s_live)
    {
        rise_clock_live();
    }
    else
    {
        s_step++;       // blocking: every frame is one step
    }
    s_drawn_step = s_step;
    rise_update();
    gate_update();
    field_update();
    effects_update();
    if (s_trace)
    {
        int c;

        // measure for tests/test_rise.py: the floor (16.16 units), target kind and look of every raised cell
        s_trace_frame++;
        for (c = 0; c < POVC_CELLS; c++)
        {
            if (s_floor[c] != 0 || s_look_of[c] != K_EMPTY || s_kind_of[c] != K_EMPTY)
            {
                fprintf(stderr, "rise: frame=%lu cell=%d h=%d kind=%d look=%d\n", s_trace_frame, c,
                        (int)s_floor[c], (int)s_kind_of[c], (int)s_look_of[c]);
            }
        }
    }
    commit();
    if (setsizeneeded)
    {
        R_ExecuteSetViewSize();
    }
    if (s_outline_on)
    {
        size_t points = (size_t)pov_view_w * pov_view_h;

        s_outline_width = pov_view_w >= POV_OUTLINE_WIDE_FROM ? 2 : 1;
        memset(pov_idbuf, 0, points * sizeof(*pov_idbuf));
        // the renderer leaves single pixels at some wall joints uncovered (upstream); they would
        // show the previous picture. Start from the outline colour: such a pixel becomes line.
        memset(I_VideoBuffer, s_outline_index, points);
    }
    pov_hole_mask = s_mask;
    pov_hole_hits = 0;
    pov_hole_fill = (unsigned char)POV_DarkestIndex();
    pov_over_on = 1;            // the overlay of the shots belongs to the viewer's own level
    if (s_field_n > 0)
    {
        // the field's veil (what was under it) is kept for this level's picture only; the levels below show none
        if (s_field_stale)
        {
            field_table();
        }
        if (pov_veil_hits > 0)
        {
            memset(s_veil, 0, sizeof(s_veil));
        }
        pov_veil_hits = 0;
        pov_veil = s_veil;
    }
    shadow_prepare();
    R_RenderPlayerView(&players[consoleplayer]);
    POV_ShadowEnd();
    pov_veil = NULL;
    pov_over_on = 0;
    if (pov_hole_hits > 0)
    {
        below_passes();
    }
    pov_hole_hits = 0;
    if (s_ink_on)
    {
        ink_pass();
    }
    if (s_outline_on)
    {
        outline_pass();
    }
    overlay_apply();
    if (POV_EFFECTS_ON)
    {
        flare_overlay();
    }
    hud_prepare();
    s_dirty = 0;
    // blocking: the window's snap ends with the first frame (a `next` ends a picture); live it ends in the
    // tick, when the filling has had its time (POV_ControlTick)
    if (!s_live)
    {
        s_snap = 0;
    }
    I_FinishUpdate();       // -> DG_DrawFrame
}

void POV_ControlTick(void)
{
    if (!s_ready)
    {
        int i;

        // the first game tics load the level; after that the game loop never runs again
        for (i = 0; i < 200 && !level_loaded(); i++)
        {
            I_StartFrame();
            TryRunTics();
        }
        if (!level_loaded())
        {
            I_Error("pov-control: the level did not load");
        }
        init_world();
        return;
    }

    if (s_live && POV_SkyActive())
    {
        // the clouds drift on the clock; a picture is due only when they moved a whole point
        POV_SkySetCloudLive((double)(I_GetTimeMS() - s_live_t0));
        if (POV_SkyDirty())
        {
            s_dirty = 1;
        }
    }
    if (s_live)
    {
        rise_clock_live();
        // the lines of one picture may arrive in two reads: the snap stays open for a while, never longer
        if (s_snap && s_snap_started && s_step - s_snap_step >= POV_SNAP_LIVE_STEPS)
        {
            s_snap = 0;
        }
    }
    pump();
    if (s_live && s_hud_say_drawn && s_step >= s_hud_say_until)
    {
        s_dirty = 1;        // the say's time is over: one more picture without it
    }
    if (s_live && s_moving_n > 0 && s_step != s_drawn_step)
    {
        s_dirty = 1;        // something travels and the clock moved: the next picture
    }
    if (s_live && s_step != s_drawn_step && things_changed())
    {
        s_dirty = 1;        // a wing beat, a swing or a landing: only when the picture would differ
    }
    if (POV_EFFECTS_ON && s_live && s_step != s_drawn_step && effects_changed())
    {
        s_dirty = 1;        // the flare ramps or pulses, a comet flies, the plague creeps
    }
    if (s_live && s_step != s_drawn_step && field_update())
    {
        s_dirty = 1;        // the field of a bunk in view crackles on: its next picture
    }
    if (s_quit)
    {
        s_done = 1;
        return;
    }
    if (s_input_done && s_pending == 0)
    {
        if (s_live && s_dirty)
        {
            render_frame();     // the last changes get one frame before the end
        }
        s_done = 1;
        return;
    }
    if (s_pending > 0)
    {
        s_pending--;
        render_frame();
    }
    else if (s_live && s_dirty)
    {
        // live: a picture only when something changed. What costs is drawing, so the cost
        // follows the writer's rate and a still world costs nothing (measured, COSMERGON.md).
        render_frame();
    }
}
