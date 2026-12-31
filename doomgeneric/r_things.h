//
// Copyright(C) 1993-1996 Id Software, Inc.
// Copyright(C) 2005-2014 Simon Howard
// Modified for cosmergon-pov, November 2026, by RKO Consult UG (haftungsbeschraenkt);
// the changes are listed in COSMERGON.md and marked "cosmergon-pov" in the code.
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
// DESCRIPTION:
//	Rendering of moving objects, sprites.
//


#ifndef __R_THINGS__
#define __R_THINGS__



// cosmergon-pov: one vissprite per thing in view; the control channel has at most 256 things
// (ids 0..255), the player is never linked into a sector. Overflow is an error (r_things.c).
// Fight (COSMERGON.md, "Walking and fighting"): at most POV_MAX_SHOTS shots show at once, each a flash and
// POV_TRACE_SEGMENTS pieces of a trace.
#define POV_MAX_SHOTS		8
#define POV_TRACE_SEGMENTS	12
#define POV_TRACE_WIDTH		5	// points across a trace (odd: the line and two on each side)
// The effects (COSMERGON.md, "Effects"): each comet, explosion and puff of a collapse is one vissprite.
#define POV_COMETS		4
#define POV_COMET_PIECES	8
#define POV_BLASTS		4
#define POV_BLAST_PIECES	20	// per explosion
#define POV_DUST_PIECES		40	// of all walls and towers that come down at once
#ifdef POV_UPSTREAM_LIMITS
#define MAXVISSPRITES  	128
#else
#define MAXVISSPRITES  	(256 + POV_MAX_SHOTS * (1 + POV_TRACE_SEGMENTS) \
			 + POV_COMETS * POV_COMET_PIECES + POV_BLASTS * POV_BLAST_PIECES + POV_DUST_PIECES)
#endif

// cosmergon-pov: the overlay sprites of a shot (r_things.c)
void R_ProjectFlash (fixed_t x, fixed_t y, fixed_t z, int frame);
void R_ProjectTrace (fixed_t x0, fixed_t y0, fixed_t z0, fixed_t x1, fixed_t y1, fixed_t z1, int frame);

extern vissprite_t	vissprites[MAXVISSPRITES];
extern vissprite_t*	vissprite_p;
extern vissprite_t	vsprsortedhead;

// Constant arrays used for psprite clipping
//  and initializing clipping.
extern short		negonearray[POV_MAX_W];
extern short		screenheightarray[POV_MAX_W];

// vars for R_DrawMaskedColumn
extern short*		mfloorclip;
extern short*		mceilingclip;
extern fixed_t		spryscale;
extern fixed_t		sprtopscreen;

extern fixed_t		pspritescale;
extern fixed_t		pspriteiscale;


void R_DrawMaskedColumn (column_t* column);


void R_SortVisSprites (void);

void R_AddSprites (sector_t* sec);
void R_AddPSprites (void);
void R_DrawSprites (void);
void R_InitSprites (char** namelist);
void R_ClearSprites (void);
void R_DrawMasked (void);

void
R_ClipVisSprite
( vissprite_t*		vis,
  int			xl,
  int			xh );


#endif
