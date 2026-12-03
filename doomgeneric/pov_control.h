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
// cosmergon-pov: control channel. The engine only DISPLAYS a world that another program
// drives with text lines on stdin (see COSMERGON.md, "Control channel").
//
// The parser and the world state live in pov_control.c. How bytes arrive (blocking until the
// next `next`, or non blocking) is a choice of the platform layer: DG_ControlRead().

#ifndef POV_CONTROL_H
#define POV_CONTROL_H

#include <stdio.h>

#include "i_video.h"      // POV_MIN_W .. POV_MAX_H

// Hard limits of the protocol (checked by the parser, derived in COSMERGON.md).
#define POVC_GRID       48          // cells per side of the window
#define POVC_CELLS      (POVC_GRID * POVC_GRID)
#define POVC_MAX_THINGS 256         // ids 0..255
#define POVC_MAX_LINE   255         // bytes per line, without the newline
#define POVC_BELOW_MAX  16          // `below <k>`: the levels under the viewer's that can be shown (COSMERGON.md, "Holes and the levels below")
#define POVC_MAX_NEXT   1000000     // frames per `next`
#define POVC_MAX_ORIGIN 1000000     // `origin`: world coordinate of cell 0, 0, within +-this
#define POVC_MAX_CLOUDS 10000000    // `clouds`: seconds on the cloud clock
#define POVC_MAX_CUBES  64          // `cube` ids 0..63
#define POVC_MAX_CUBE_POS 10000     // grid position of a cube within +-this
#define POVC_DIM_MIN    8           // cells a side of a cube
#define POVC_DIM_MAX    1024
#define POVC_MAX_MSGS   20          // rejection messages on stderr

// True when the command line has -pov-control. Everything below is inert without it.
#include <stdint.h>

int POV_ControlEnabled(void);

// The palette that is set now (768 bytes, called by I_SetPalette): the bunk's field mixes the colours of it ("The bunk's field").
void POV_FieldPalette(const unsigned char *palette);

// The HUD on the finished true-colour picture (w x h points, 0x00RRGGBB), called by I_FinishUpdate (COSMERGON.md, "HUD").
void POV_ControlHudOverlay(uint32_t *buf, int w, int h);

// Platform choice, call before the first tick. live = 0: reading blocks until `next`,
// `quit` or end of input (deterministic). live = 1: reading never blocks, a frame is drawn
// in every tick in which something changed (and once at the start).
void POV_ControlSetLive(int live);
int POV_ControlIsLive(void);

// Picture size in points (COSMERGON.md, "Picture size"): 160..1280 x 100..800. Returns 1 when taken
// (the next frame has that size and is shown 1 : 1), 0 when outside the range (nothing changes).
// Used by the `size` line and by a platform layer that follows its window.
int POV_ControlRequestSize(int width, int height);

// A window layer's size in pixels, any size from the minimum up (COSMERGON.md, "Picture size"): the picture is
// the window's own size inside the limits, above them the largest picture of the window's shape inside the limits.
// Returns 0 nothing taken (below the minimum, or a shape no picture inside the limits has), 1 taken as it is, 2 fitted
// (the picture is then pov_view_w x pov_view_h, i_video.h).
int POV_ControlFitSize(int width, int height);

// One iteration of the main loop (called by doomgeneric_Tick in place of the game loop).
void POV_ControlTick(void);

// True once `quit` or end of input was reached and nothing is left to draw.
int POV_ControlDone(void);

// Platform layer: key H, shows or hides the HUD (COSMERGON.md, "HUD"). Nothing in a build with -DPOV_NO_HUD.
void POV_ControlToggleHud(void);

// Prints "control: lines=<n> rejected=<m>" (once).
void POV_ControlSummary(FILE *out);

// Platform layer: read up to max bytes from the control input.
//   returns > 0   number of bytes read
//   returns 0     nothing available now (only when wait == 0)
//   returns < 0   end of input (or read error)
// wait != 0 blocks until data or end of input.
int DG_ControlRead(unsigned char *buf, int max, int wait);

// The renderer asks once a picture for the flash and the trace of the shots seen now (pov_control.c, r_things.c R_DrawMasked).
void POV_FightSprites(void);

extern int pov_hw_vissprites;       // high water mark (r_things.c)

#endif
