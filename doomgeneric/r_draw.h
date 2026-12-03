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
//	System specific interface stuff.
//


#ifndef __R_DRAW__
#define __R_DRAW__




extern lighttable_t*	dc_colormap;
extern int		dc_x;
// cosmergon-pov: outline pass (r_draw.c)
extern unsigned short *pov_idbuf;
extern unsigned short pov_wall_id;
// cosmergon-pov (COSMERGON.md, "The bunk's field"): a column of the force field, drawn by R_RenderMaskedSegRange for a middle
// texture of the field: every texel of an index with a weight in pov_field_alpha is mixed into the picture under it by the table
// pov_field_tab[texel][what is there]. pov_veil (NULL: the field is not drawn) keeps, per point, 1 + the index that was there
// before the first veil lay on it (the outline pass reads the classes from it).
extern unsigned char pov_field_tab[256][256];
extern unsigned char pov_field_alpha[256];
extern unsigned short *pov_veil;
extern int pov_veil_hits;
void R_DrawFieldColumn (void);
extern int pov_field_tex0;           // the first of the field's textures (they are numbered one after the other), -1 none
extern int pov_field_texn;           // how many
// cosmergon-pov: holes in the floor (pov_control.c, COSMERGON.md "Holes and the levels below"). The floor plane with the
// picture number `numflats` is a hole: R_MapPlane fills it with pov_hole_fill and marks it in pov_hole_mask (NULL: no mark).
extern unsigned char *pov_hole_mask;
extern int pov_hole_hits;            // points marked since the counter was cleared
extern int pov_hole_plane;           // 1 while the spans of a hole plane are made
extern unsigned char pov_hole_fill;  // the palette index a hole is filled with
// cosmergon-pov: the overlay of a shot (COSMERGON.md, "Walking and fighting"): drawn after the outline pass so that no outline
// grows round it. pov_over holds colour + 1 (0: nothing) at the offset a point has in the picture; pov_over_list the offsets set.
// POV_OVER_MAX: 8 shots x 1280 points x POV_TRACE_WIDTH (51,200) and the flashes.
#define POV_OVER_MAX 65536
extern unsigned short pov_over[];
extern int pov_over_list[POV_OVER_MAX];
extern int pov_over_n;
extern int pov_over_on;              // 1 while the pass of the viewer's own level is drawn: overlay sprites are made only then
extern int		dc_yl;
extern int		dc_yh;
extern fixed_t		dc_iscale;
extern fixed_t		dc_texturemid;

// first pixel in a column
extern byte*		dc_source;		


// The span blitting interface.
// Hook in assembler or system specific BLT
//  here.
void 	R_DrawColumn (void);
void 	R_DrawColumnLow (void);

// The Spectre/Invisibility effect.
void 	R_DrawFuzzColumn (void);
void 	R_DrawFuzzColumnLow (void);

// Draw with color translation tables,
//  for player sprite rendering,
//  Green/Red/Blue/Indigo shirts.
void	R_DrawTranslatedColumn (void);
void	R_DrawTranslatedColumnLow (void);

void
R_VideoErase
( unsigned	ofs,
  int		count );

extern int		ds_y;
extern int		ds_x1;
extern int		ds_x2;

extern lighttable_t*	ds_colormap;

extern fixed_t		ds_xfrac;
extern fixed_t		ds_yfrac;
extern fixed_t		ds_xstep;
extern fixed_t		ds_ystep;

// start of a 64*64 tile image
extern byte*		ds_source;		

extern byte*		translationtables;
extern byte*		dc_translation;


// Span blitting for rows, floor/ceiling.
// No Sepctre effect needed.
void 	R_DrawSpan (void);
extern int pov_tex_dshift;	// r_segs.c
extern int pov_flat_bits;
extern int pov_flat_dshift;
void 	R_DrawColumnTall (void);	// cosmergon-pov: rows masked with 255 (themed walls)
void 	R_DrawSpanFine (void);	// cosmergon-pov: full 16.16 position, see r_draw.c

// Low resolution mode, 160x200?
void 	R_DrawSpanLow (void);


void
R_InitBuffer
( int		width,
  int		height );


// Initialize color translation tables,
//  for player rendering etc.
void	R_InitTranslationTables (void);



// Rendering function.
void R_FillBackScreen (void);

// If the view size is not full screen, draws a border around it.
void R_DrawViewBorder (void);



#endif
