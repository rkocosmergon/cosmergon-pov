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
// cosmergon-pov: the sky of a theme (COSMERGON.md, "The sky"). Drawn per point, not from a texture
// column: bands of elevation, stars, sun or moon, drifting clouds, and the colours of the time of day.
// Inert without the theme lumps POVSKY and POVCLD.

#ifndef POV_SKY_H
#define POV_SKY_H

// Looks for the lumps (after the theme is loaded). Returns 1 when the sky is ours.
int POV_SkyLoad(void);
int POV_SkyActive(void);

// `daytime`: minutes 0..1439, local time chosen by the sender. Default 720.
void POV_SkySetMinute(int minute);
int  POV_SkyMinute(void);
// The 256 colours (768 bytes) of a minute of the day, interpolated between the key palettes.
void POV_SkyPalette(int minute, unsigned char *out768);

// World time of the clouds in milliseconds: the base set by the `clouds` line plus the live clock.
void POV_SkySetCloudBase(double ms);
void POV_SkySetCloudLive(double ms);
// Where the field lies in the world: the grid position of its cube, the level of the field in the cube, the cube's
// dimension in cells (`world` line); the world coordinates of the window's cell 0, 0 (`origin` line).
void POV_SkySetWorld(int cx, int cy, int cz, int level, int dim);
void POV_SkySetOrigin(int ox, int oy);
// Neighbour cubes (`cube` / `nocube`), ids 0..63.
void POV_SkyCube(int id, int cx, int cy, int cz, int dim);
void POV_SkyNoCube(int id);
// True when a cloud has moved a whole point since the picture drawn last (live mode draws only then).
int POV_SkyDirty(void);

// The clock (`clock` and `place` lines, COSMERGON.md "The sky and the shadows follow the clock"): with it the sun and the moon stand
// where the astronomy puts them for a time and a place, the day's palette is chosen by the sun's height, and the shadows have
// their light. Without it the sky is the old one (`daytime`, the fixed arc). Works without a theme (the sky itself only with one).
typedef struct
{
    int on;                                   // a `clock` line has come
    double sun_az, sun_el;                    // world axes: 0 = east, counter-clockwise (north 90), degrees
    int sun_rising;
    double moon_az, moon_el, moon_lit, moon_phase;      // lit: share of the disc 0..1; phase: angle sun-moon-earth (0 full, 180 new)
} pov_bodies_t;
void POV_SkySetClock(double unix_s);
void POV_SkySetPlace(double lat, double lon);
const pov_bodies_t *POV_SkyBodies(void);
// The key of the day (a minute 0..1439 of the palettes of `POV_SkyPalette`) that the sun's height and side choose; tools/theme_day.minute_of_sun.
int POV_SkySunMinute(double el, int rising);

// Once per picture, before the planes (needs viewangle and the view size).
void POV_SkyBegin(void);
// One sky column: rows yl..yh of column x.
void POV_SkyColumn(int x, int yl, int yh);

#endif
