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
// cosmergon-pov: cast shadows of the sun and the moon (COSMERGON.md, "Shadows"; cos20 #1039, package P3).
// Not built with -DPOV_NO_SHADOWS (the callers are then empty macros).

#ifndef POV_SHADOW_H
#define POV_SHADOW_H

#define POV_SH_CELLS     48
#define POV_SH_PER_CELL  8                             // texels along a cell edge (16 units); see COSMERGON.md for why not 4
#define POV_SH_N         (POV_SH_CELLS * POV_SH_PER_CELL)
#define POV_SH_WALL_EL   8.7                           // degrees: the border wall (512 units over 3072, eye 41) hides what is lower

// What the renderer needs from one cell of the window, per frame: the height of what stands on it (the top of a block, a
// wall or a tower; for a bunk the rim's height), the floor a body or a shadow lies on, and whether a roof covers the floor.
typedef struct
{
    short top;
    short floor;
    unsigned char covered;
} pov_sh_cell_t;

#include "pov_sky.h"

#ifdef POV_NO_SHADOWS

#define pov_shadow_on 0
#define pov_shadow_plane 0
#define pov_wall_shade 0
#define POV_ShadowLoad()            ((void)0)
#define POV_ShadowSetEnabled(on)    ((void)(on))
#define POV_ShadowEnabled()         0
#define POV_ShadowBegin(cells)      ((void)(cells))
#define POV_ShadowThing(x, y, r, zb, zt, floor) ((void)0)
#define POV_ShadowEnd()             ((void)0)
#define POV_ShadowRebuilds()        0
#define POV_ShadowStrength()        0.0
#define POV_ShadowPaletteIndices(a, b) 0

#else

extern int pov_shadow_on;           // 1 from POV_ShadowBegin to POV_ShadowEnd when the shadows are drawn
extern int pov_shadow_plane;        // 1 while the floor plane drawn now lies in the viewer's level and below the eye (r_plane.c)
extern int pov_wall_shade;          // 0, 1: the face in view looks away from the light, 2: towards it (set per seg, r_segs.c)

// Once, after the theme is loaded (looks for the lump POVSHD).
void POV_ShadowLoad(void);
// `shadows 0|1`.
void POV_ShadowSetEnabled(int on);
int  POV_ShadowEnabled(void);
// Per picture, before the planes: the window's cells; takes the light from the clock (pov_sky.c). Builds the map if the cells or
// the light changed by more than 0.25 degrees.
void POV_ShadowBegin(const pov_sh_cell_t *cells);
// After POV_ShadowBegin: a thing as a cylinder (map units; z over its floor) casts its shadow into this picture's map.
void POV_ShadowThing(double x, double y, double radius, double z_bottom, double z_top, int floor_h);
void POV_ShadowEnd(void);
// Statistics: how many times the map of the cells was built; the strength of the light now (sun 1, moon: its share lit).
int  POV_ShadowRebuilds(void);
double POV_ShadowStrength(void);

// Renderer hooks.
void POV_ShadowSpan(void);                                  // r_plane.c: instead of spanfunc on a floor in view
const unsigned char *POV_ShadowWallMap(const unsigned char *colormap);   // r_segs.c: pov_wall_shade 1 or 2
void POV_ShadowSegSetup(int dx, int dy);                    // r_segs.c: the seg's direction (map units), sets pov_wall_shade
// The palette indices the moon's shadow colour is mixed into (pov_control.c, sky_palette): 4 shadow and the 4 ground colours.
int  POV_ShadowPaletteIndices(int *shadow4, int *ground4);

#endif
#endif
