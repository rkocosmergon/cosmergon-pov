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
// cosmergon-pov: cast shadows. See pov_shadow.h and COSMERGON.md ("Shadows").
//
// A map of the window from above, POV_SH_PER_CELL texels to a cell edge: one byte a texel, 1 = in shadow. A body of height h
// (a wall, a block, a tower, the rim) throws a shadow of length h / tan(elevation) away from the light (azimuth + 180 degrees):
// the shadow of the prism is the convex hull of its footprint and the footprint moved by that vector. The map holds the union
// of those hulls and is built as the dual of it: a texel on a floor of height f is dark when, going from it towards the light,
// the height of what stands on the cell beneath the ray is above f + d * tan(elevation) at distance d (the ray is blocked).
// A texel is in the hull of the prism exactly then (a prism has vertical faces: its hull and the shadow ray agree), and the
// same march gives the shadow of a block on the top of a lower one. Things are cylinders: the hull of two discs (a capsule),
// moved by z / tan(elevation): a bird in the air throws its shadow away from the place under it.
//
// The map is built again when a cell changed or the light moved by more than 0.25 degrees; things are drawn into a copy of it
// every picture. The floor takes a darker COLORMAP table where the map says shadow (a table of its own, made from the theme's
// lump POVSHD; without a theme six rows darker of Doom's own light tables), a wall that looks away from the light a darker
// tone of its own colour (two tones of a face exist in every theme: the one towards the sun and the one away).

#include <math.h>
#include <string.h>

#include "doomdef.h"
#include "i_system.h"
#include "m_fixed.h"
#include "r_data.h"
#include "r_draw.h"
#include "r_local.h"
#include "w_wad.h"
#include "z_zone.h"

#include "pov_shadow.h"
#include "pov_sky.h"

#ifndef POV_NO_SHADOWS

#define CELL_UNITS   128.0
#define TEXEL        (CELL_UNITS / POV_SH_PER_CELL)
#define WINDOW_UNITS (CELL_UNITS * POV_SH_CELLS)
#define MAP_ORIGIN   3072                          // map coordinate of the window's south-west corner (negated)
#define LIGHT_MOVE   0.25                          // degrees: the light has moved this far, the map is built again
#define FALLBACK_ROWS 6                            // no theme: rows of Doom's light tables darker
#define FLOOR_SHIFT  20                            // 16 units a texel in 16.16
#if POV_SH_PER_CELL != 8
#error "POV_SHADOW_SHIFT assumes 8 texels to a cell"
#endif

int pov_shadow_on = 0;
int pov_shadow_plane = 0;
int pov_wall_shade = 0;

static int s_enabled = 1;
static unsigned char s_static[POV_SH_N * POV_SH_N];
static unsigned char s_map[POV_SH_N * POV_SH_N];
static pov_sh_cell_t s_cells[POV_SH_CELLS * POV_SH_CELLS];
static int s_built = 0, s_rebuilds = 0;
static double s_built_az = 0.0, s_built_el = 0.0;
static double s_az = 0.0, s_el = 0.0, s_tan_el = 1.0, s_strength = 0.0;
static double s_lx = 1.0, s_ly = 0.0;               // the unit vector towards the light

// POVSHD
static int s_have = 0;
static unsigned char s_shadow_idx[4], s_ground_idx[4];
static unsigned char *s_cm_floor = NULL, *s_cm_dark = NULL, *s_cm_light = NULL;
static int s_cm_len = 0;

void POV_ShadowSetEnabled(int on) { s_enabled = on; }
int POV_ShadowEnabled(void) { return s_enabled; }
int POV_ShadowRebuilds(void) { return s_rebuilds; }
double POV_ShadowStrength(void) { return s_have && s_strength > 0.0 ? s_strength : 0.0; }

int POV_ShadowPaletteIndices(int *shadow4, int *ground4)
{
    int i;

    if (!s_have)
    {
        return 0;
    }
    for (i = 0; i < 4; i++)
    {
        shadow4[i] = s_shadow_idx[i];
        ground4[i] = s_ground_idx[i];
    }
    return 1;
}

static unsigned char *mapped_copy(const unsigned char *colormap, const unsigned char *map)
{
    unsigned char *out = Z_Malloc((size_t)s_cm_len, PU_STATIC, NULL);
    int i;

    for (i = 0; i < s_cm_len; i++)
    {
        out[i] = map[colormap[i]];
    }
    return out;
}

void POV_ShadowLoad(void)
{
    int lump = W_CheckNumForName("POVSHD"), cm = W_CheckNumForName("COLORMAP");
    const unsigned char *d;

    s_have = 0;
    if (lump < 0 || cm < 0)
    {
        return;
    }
    d = W_CacheLumpNum(lump, PU_STATIC);
    if (W_LumpLength(lump) != 8 + 8 + 768 || memcmp(d, "POVH", 4) != 0 || d[4] != 1)
    {
        I_Error("pov-shadow: POVSHD has the wrong magic, version or size");
    }
    memcpy(s_shadow_idx, d + 8, 4);
    memcpy(s_ground_idx, d + 12, 4);
    s_cm_len = W_LumpLength(cm);
    s_cm_floor = mapped_copy(colormaps, d + 16);
    s_cm_dark = mapped_copy(colormaps, d + 16 + 256);
    s_cm_light = mapped_copy(colormaps, d + 16 + 512);
    s_have = 1;
}

// ---------------------------------------------------------------------------------------
// The map of the cells
// ---------------------------------------------------------------------------------------
static const pov_sh_cell_t *cell_at(double x, double y)
{
    int cx, cy;

    if (x < 0.0 || y < 0.0 || x >= WINDOW_UNITS || y >= WINDOW_UNITS)
    {
        return NULL;
    }
    cx = (int)(x * (1.0 / CELL_UNITS));
    cy = (int)(y * (1.0 / CELL_UNITS));
    return &s_cells[cy * POV_SH_CELLS + cx];
}

static void build_static(void)
{
    int top_max = -32768, tx, ty;
    const double step = TEXEL / 2.0;
    int i;

    for (i = 0; i < POV_SH_CELLS * POV_SH_CELLS; i++)
    {
        if (s_cells[i].top > top_max)
        {
            top_max = s_cells[i].top;
        }
    }
    memset(s_static, 0, sizeof(s_static));
    for (ty = 0; ty < POV_SH_N; ty++)
    {
        for (tx = 0; tx < POV_SH_N; tx++)
        {
            const double x = (tx + 0.5) * TEXEL, y = (ty + 0.5) * TEXEL;
            const pov_sh_cell_t *own = &s_cells[(ty / POV_SH_PER_CELL) * POV_SH_CELLS + tx / POV_SH_PER_CELL];
            double reach, d;

            if (own->covered)
            {
                s_static[ty * POV_SH_N + tx] = 1;       // a roof is over it
                continue;
            }
            if (top_max <= own->floor)
            {
                continue;
            }
            reach = (top_max - own->floor) / s_tan_el;
            for (d = step; d <= reach; d += step)
            {
                const pov_sh_cell_t *c = cell_at(x + s_lx * d, y + s_ly * d);

                if (c == NULL)
                {
                    break;
                }
                if (c->top > own->floor + d * s_tan_el + 0.01)
                {
                    s_static[ty * POV_SH_N + tx] = 1;
                    break;
                }
            }
        }
    }
    s_built = 1;
    s_built_az = s_az;
    s_built_el = s_el;
    s_rebuilds++;
}

void POV_ShadowBegin(const pov_sh_cell_t *cells)
{
    const pov_bodies_t *b = POV_SkyBodies();

    pov_shadow_on = 0;
    s_strength = 0.0;
    if (!s_enabled || !b->on)
    {
        return;
    }
    if (b->sun_el >= POV_SH_WALL_EL)
    {
        s_az = b->sun_az;
        s_el = b->sun_el;
        s_strength = 1.0;
    }
    else if (b->moon_el >= POV_SH_WALL_EL && b->moon_lit > 0.05)
    {
        s_az = b->moon_az;
        s_el = b->moon_el;
        s_strength = b->moon_lit;
    }
    else
    {
        return;                             // nothing stands over the border wall: no shadow
    }
    s_tan_el = tan(s_el * M_PI / 180.0);
    s_lx = cos(s_az * M_PI / 180.0);
    s_ly = sin(s_az * M_PI / 180.0);
    if (!s_built || memcmp(s_cells, cells, sizeof(s_cells)) != 0 || fabs(remainder(s_az - s_built_az, 360.0)) > LIGHT_MOVE || fabs(s_el - s_built_el) > LIGHT_MOVE)
    {
        memcpy(s_cells, cells, sizeof(s_cells));
        build_static();
    }
    memcpy(s_map, s_static, sizeof(s_map));
    pov_shadow_on = 1;
}

void POV_ShadowEnd(void)
{
    pov_shadow_on = 0;
    pov_shadow_plane = 0;
    pov_wall_shade = 0;
}

void POV_ShadowThing(double x, double y, double radius, double z_bottom, double z_top, int floor_h)
{
    const double wx = x + MAP_ORIGIN, wy = y + MAP_ORIGIN;
    const double ax = wx - s_lx * z_bottom / s_tan_el, ay = wy - s_ly * z_bottom / s_tan_el;       // away from the light
    const double bx = wx - s_lx * z_top / s_tan_el, by = wy - s_ly * z_top / s_tan_el;
    const double sx = bx - ax, sy = by - ay, len2 = sx * sx + sy * sy;
    double lox, hix, loy, hiy;
    int tx, ty, tx0, tx1, ty0, ty1;

    if (!pov_shadow_on)
    {
        return;
    }
    lox = (ax < bx ? ax : bx) - radius;
    hix = (ax > bx ? ax : bx) + radius;
    loy = (ay < by ? ay : by) - radius;
    hiy = (ay > by ? ay : by) + radius;
    tx0 = (int)floor(lox / TEXEL);
    tx1 = (int)floor(hix / TEXEL);
    ty0 = (int)floor(loy / TEXEL);
    ty1 = (int)floor(hiy / TEXEL);
    for (ty = ty0 < 0 ? 0 : ty0; ty <= ty1 && ty < POV_SH_N; ty++)
    {
        for (tx = tx0 < 0 ? 0 : tx0; tx <= tx1 && tx < POV_SH_N; tx++)
        {
            const double px = (tx + 0.5) * TEXEL - ax, py = (ty + 0.5) * TEXEL - ay;
            const double t = len2 > 0.0 ? fmax(0.0, fmin(1.0, (px * sx + py * sy) / len2)) : 0.0;
            const double dx = px - t * sx, dy = py - t * sy;
            const pov_sh_cell_t *c;

            if (dx * dx + dy * dy > radius * radius)
            {
                continue;
            }
            c = cell_at((tx + 0.5) * TEXEL, (ty + 0.5) * TEXEL);
            if (c != NULL && c->floor == floor_h)         // it falls on the floor it stands on, not on the next one
            {
                s_map[ty * POV_SH_N + tx] = 1;
            }
        }
    }
}

// ---------------------------------------------------------------------------------------
// The renderer's side
// ---------------------------------------------------------------------------------------
static const byte *floor_shadow_table(const byte *cm)
{
    if (s_have)
    {
        const long off = (long)(cm - colormaps);

        return off >= 0 && off < s_cm_len ? s_cm_floor + off : cm;
    }
    return cm + FALLBACK_ROWS * 256 > colormaps + 31 * 256 ? colormaps + 31 * 256 : cm + FALLBACK_ROWS * 256;
}

void POV_ShadowSpan(void)
{
    const int x1 = ds_x1, x2 = ds_x2;
    const fixed_t xf = ds_xfrac, yf = ds_yfrac;
    const long long bias = (long long)MAP_ORIGIN * FRACUNIT;
    long long px = (long long)xf + bias, py = -(long long)yf + bias;
    const long long sx = ds_xstep, sy = -(long long)ds_ystep;
    const byte *lit = ds_colormap, *dark = floor_shadow_table(lit);
    int x, start = x1, cur = 0;

    for (x = x1; x <= x2; x++, px += sx, py += sy)
    {
        const int tx = (int)(px >> FLOOR_SHIFT), ty = (int)(py >> FLOOR_SHIFT);
        const int s = (px >= 0 && py >= 0 && tx < POV_SH_N && ty < POV_SH_N) ? s_map[ty * POV_SH_N + tx] : 0;

        if (x == x1)
        {
            cur = s;
        }
        else if (s != cur)
        {
            ds_x1 = start;
            ds_x2 = x - 1;
            ds_xfrac = xf + (fixed_t)((long long)(start - x1) * ds_xstep);
            ds_yfrac = yf + (fixed_t)((long long)(start - x1) * ds_ystep);
            ds_colormap = (lighttable_t *)(cur ? dark : lit);
            spanfunc();
            start = x;
            cur = s;
        }
    }
    ds_x1 = start;
    ds_x2 = x2;
    ds_xfrac = xf + (fixed_t)((long long)(start - x1) * ds_xstep);
    ds_yfrac = yf + (fixed_t)((long long)(start - x1) * ds_ystep);
    ds_colormap = (lighttable_t *)(cur ? dark : lit);
    spanfunc();
    ds_colormap = (lighttable_t *)lit;
}

void POV_ShadowSegSetup(int dx, int dy)
{
    double len, dot;

    pov_wall_shade = 0;
    if (!pov_shadow_on || !s_have)
    {
        return;
    }
    // the visible side of a seg is on the right of its direction: its normal is (dy, -dx)
    len = sqrt((double)dx * dx + (double)dy * dy);
    if (len <= 0.0)
    {
        return;
    }
    dot = ((double)dy * s_lx - (double)dx * s_ly) / len;
    pov_wall_shade = dot > 0.05 ? 2 : (dot < -0.05 ? 1 : 0);
}

const unsigned char *POV_ShadowWallMap(const unsigned char *colormap)
{
    const long off = (long)(colormap - colormaps);

    if (off < 0 || off >= s_cm_len)
    {
        return colormap;
    }
    return (pov_wall_shade == 1 ? s_cm_dark : s_cm_light) + off;
}

#endif
