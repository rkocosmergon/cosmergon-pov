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
//	Refresh of things, i.e. objects represented by sprites.
//




#include <math.h>
#include <stdint.h>
#include <string.h>
#include <stdio.h>
#include <stdlib.h>


#include "deh_main.h"
#include "doomdef.h"

#include "i_swap.h"
#include "i_system.h"
#include "z_zone.h"
#include "w_wad.h"

#include "r_local.h"

#include "doomstat.h"
#ifdef POV_VIEW_ONLY
#include "pov_control.h"	// cosmergon-pov
#endif



// cosmergon-pov: MINZ follows the picture width (pov_minz, r_main.c): FRACUNIT*4 at 320 wide
#define BASEYCENTER			100

//void R_DrawColumn (void);
//void R_DrawFuzzColumn (void);



typedef struct
{
    int		x1;
    int		x2;
	
    int		column;
    int		topclip;
    int		bottomclip;

} maskdraw_t;



//
// Sprite rotation 0 is facing the viewer,
//  rotation 1 is one angle turn CLOCKWISE around the axis.
// This is not the same as the angle,
//  which increases counter clockwise (protractor).
// There was a lot of stuff grabbed wrong, so I changed it...
//
fixed_t		pspritescale;
fixed_t		pspriteiscale;

lighttable_t**	spritelights;

// constant arrays
//  used for psprite clipping and initializing clipping
short		negonearray[POV_MAX_W];
short		screenheightarray[POV_MAX_W];


//
// INITIALIZATION FUNCTIONS
//

// variables used to look up
//  and range check thing_t sprites patches
spritedef_t*	sprites;
int		numsprites;

spriteframe_t	sprtemp[29];
int		maxframe;
char*		spritename;




//
// R_InstallSpriteLump
// Local function for R_InitSprites.
//
void
R_InstallSpriteLump
( int		lump,
  unsigned	frame,
  unsigned	rotation,
  boolean	flipped )
{
    int		r;
	
    if (frame >= 29 || rotation > 8)
	I_Error("R_InstallSpriteLump: "
		"Bad frame characters in lump %i", lump);
	
    if ((int)frame > maxframe)
	maxframe = frame;
		
    if (rotation == 0)
    {
	// the lump should be used for all rotations
	if (sprtemp[frame].rotate == false)
	    I_Error ("R_InitSprites: Sprite %s frame %c has "
		     "multip rot=0 lump", spritename, 'A'+frame);

	if (sprtemp[frame].rotate == true)
	    I_Error ("R_InitSprites: Sprite %s frame %c has rotations "
		     "and a rot=0 lump", spritename, 'A'+frame);
			
	sprtemp[frame].rotate = false;
	for (r=0 ; r<8 ; r++)
	{
	    sprtemp[frame].lump[r] = lump - firstspritelump;
	    sprtemp[frame].flip[r] = (byte)flipped;
	}
	return;
    }
	
    // the lump is only used for one rotation
    if (sprtemp[frame].rotate == false)
	I_Error ("R_InitSprites: Sprite %s frame %c has rotations "
		 "and a rot=0 lump", spritename, 'A'+frame);
		
    sprtemp[frame].rotate = true;

    // make 0 based
    rotation--;		
    if (sprtemp[frame].lump[rotation] != -1)
	I_Error ("R_InitSprites: Sprite %s : %c : %c "
		 "has two lumps mapped to it",
		 spritename, 'A'+frame, '1'+rotation);
		
    sprtemp[frame].lump[rotation] = lump - firstspritelump;
    sprtemp[frame].flip[rotation] = (byte)flipped;
}




//
// R_InitSpriteDefs
// Pass a null terminated list of sprite names
//  (4 chars exactly) to be used.
// Builds the sprite rotation matrixes to account
//  for horizontally flipped sprites.
// Will report an error if the lumps are inconsistant. 
// Only called at startup.
//
// Sprite lump names are 4 characters for the actor,
//  a letter for the frame, and a number for the rotation.
// A sprite that is flippable will have an additional
//  letter/number appended.
// The rotation character can be 0 to signify no rotations.
//
void R_InitSpriteDefs (char** namelist) 
{ 
    char**	check;
    int		i;
    int		l;
    int		frame;
    int		rotation;
    int		start;
    int		end;
    int		patched;
		
    // count the number of sprite names
    check = namelist;
    while (*check != NULL)
	check++;

    numsprites = check-namelist;
	
    if (!numsprites)
	return;
		
    sprites = Z_Malloc(numsprites *sizeof(*sprites), PU_STATIC, NULL);
	
    start = firstspritelump-1;
    end = lastspritelump+1;
	
    // scan all the lump names for each of the names,
    //  noting the highest frame letter.
    // Just compare 4 characters as ints
    for (i=0 ; i<numsprites ; i++)
    {
	spritename = DEH_String(namelist[i]);
	memset (sprtemp,-1, sizeof(sprtemp));
		
	maxframe = -1;
	
	// scan the lumps,
	//  filling in the frames for whatever is found
	for (l=start+1 ; l<end ; l++)
	{
	    if (!strncasecmp(lumpinfo[l].name, spritename, 4))
	    {
		frame = lumpinfo[l].name[4] - 'A';
		rotation = lumpinfo[l].name[5] - '0';

		if (modifiedgame)
		    patched = W_GetNumForName (lumpinfo[l].name);
		else
		    patched = l;

		R_InstallSpriteLump (patched, frame, rotation, false);

		if (lumpinfo[l].name[6])
		{
		    frame = lumpinfo[l].name[6] - 'A';
		    rotation = lumpinfo[l].name[7] - '0';
		    R_InstallSpriteLump (l, frame, rotation, true);
		}
	    }
	}
	
	// check the frames that were found for completeness
	if (maxframe == -1)
	{
	    sprites[i].numframes = 0;
	    continue;
	}
		
	maxframe++;
	
	for (frame = 0 ; frame < maxframe ; frame++)
	{
	    switch ((int)sprtemp[frame].rotate)
	    {
	      case -1:
		// no rotations were found for that frame at all
		I_Error ("R_InitSprites: No patches found "
			 "for %s frame %c", spritename, frame+'A');
		break;
		
	      case 0:
		// only the first rotation is needed
		break;
			
	      case 1:
		// must have all 8 frames
		for (rotation=0 ; rotation<8 ; rotation++)
		    if (sprtemp[frame].lump[rotation] == -1)
			I_Error ("R_InitSprites: Sprite %s frame %c "
				 "is missing rotations",
				 spritename, frame+'A');
		break;
	    }
	}
	
	// allocate space for the frames present and copy sprtemp to it
	sprites[i].numframes = maxframe;
	sprites[i].spriteframes = 
	    Z_Malloc (maxframe * sizeof(spriteframe_t), PU_STATIC, NULL);
	memcpy (sprites[i].spriteframes, sprtemp, maxframe*sizeof(spriteframe_t));
    }

}




//
// GAME FUNCTIONS
//
vissprite_t	vissprites[MAXVISSPRITES];
vissprite_t*	vissprite_p;
int		newvissprite;



//
// R_InitSprites
// Called at program start.
//
void R_InitSprites (char** namelist)
{
    int		i;
	
    for (i=0 ; i<POV_MAX_W ; i++)
    {
	negonearray[i] = -1;
    }
	
    R_InitSpriteDefs (namelist);
}



//
// R_ClearSprites
// Called at frame start.
//
void R_ClearSprites (void)
{
    vissprite_p = vissprites;
}


//
// R_NewVisSprite
//
vissprite_t	overflowsprite;
int		pov_hw_vissprites;	// cosmergon-pov: high water mark, printed by the headless build

vissprite_t* R_NewVisSprite (void)
{
    // cosmergon-pov: the limit is derived (r_things.h); exceeding it is a bug, not a quiet drop.
#ifndef POV_UPSTREAM_LIMITS
    if (vissprite_p == &vissprites[MAXVISSPRITES])
	I_Error ("R_NewVisSprite: no more vissprites (%d)", MAXVISSPRITES);
    if (vissprite_p - vissprites + 1 > pov_hw_vissprites)
	pov_hw_vissprites = (int)(vissprite_p - vissprites) + 1;
#endif
    if (vissprite_p == &vissprites[MAXVISSPRITES])
	return &overflowsprite;
    
    vissprite_p->povsub = 0;	// cosmergon-pov
    vissprite_p++;
    return vissprite_p-1;
}



//
// R_DrawMaskedColumn
// Used for sprites and masked mid textures.
// Masked means: partly transparent, i.e. stored
//  in posts/runs of opaque pixels.
//
short*		mfloorclip;
short*		mceilingclip;

fixed_t		spryscale;
fixed_t		sprtopscreen;

// cosmergon-pov (COSMERGON.md, "Walking and fighting"): the column drawer of an overlay sprite. It does what R_DrawColumn does
// (same source, same colormap, same steps) but writes into pov_over, not into the picture.
static void R_DrawOverlayColumn (void)
{
    int		count = dc_yh - dc_yl;
    fixed_t	frac = dc_texturemid + (dc_yl-centery)*dc_iscale;
    int		row;
    extern int	columnofs[];

    if (count < 0)
	return;
    for (row = dc_yl; row <= dc_yh; row++, frac += dc_iscale)
    {
	const int p = row * pov_stride + columnofs[dc_x];

	if (pov_over[p] == 0 && pov_over_n < POV_OVER_MAX)
	    pov_over_list[pov_over_n++] = p;
	pov_over[p] = (unsigned short)(dc_colormap[dc_source[(frac>>FRACBITS)&127]] + 1);
    }
}

int pov_sub_row = -1;	// cosmergon-pov: -1 no sunk thing is drawn; else the first row under the floor line

// cosmergon-pov: the drawing of dc_yl..dc_yh of the column, and what a sprite point covers: the overlay of a shot behind it and a
// hole point ("Holes and the levels below").
static void pov_column_run (void)
{
    colfunc ();
    if (pov_over_on && pov_over_n > 0 && colfunc != R_DrawOverlayColumn)
    {
	extern int columnofs[];
	int row;

	for (row = dc_yl; row <= dc_yh; row++)
	    pov_over[row * pov_stride + columnofs[dc_x]] = 0;
    }
    if (pov_hole_mask != NULL && pov_hole_hits > 0 && colfunc != R_DrawOverlayColumn)
    {
	extern int columnofs[];
	int row;

	for (row = dc_yl; row <= dc_yh; row++)
	    pov_hole_mask[row * pov_stride + columnofs[dc_x]] = 0;
    }
}

// cosmergon-pov (COSMERGON.md, "Falling"): a thing whose feet are under the floor of its cell, in a hole. The rows above the line
// where the floor stands at the thing's depth (pov_sub_row) are drawn as always; the rows under it only where a hole point is
// marked, so the rim of the hole hides what is under the floor around it. What is drawn clears the points.
static void pov_sub_column (void)
{
    extern int columnofs[];
    const int yl = dc_yl;
    const int yh = dc_yh;
    int row;

    if (yl < pov_sub_row)
    {
	dc_yh = yh < pov_sub_row - 1 ? yh : pov_sub_row - 1;
	pov_column_run ();
	dc_yh = yh;
    }
    if (pov_hole_mask == NULL || pov_hole_hits <= 0)
	return;
    row = yl > pov_sub_row ? yl : pov_sub_row;
    while (row <= yh)
    {
	if (pov_hole_mask[row * pov_stride + columnofs[dc_x]] == 0)
	{
	    row++;
	    continue;
	}
	dc_yl = row;
	while (row <= yh && pov_hole_mask[row * pov_stride + columnofs[dc_x]] != 0)
	    row++;
	dc_yh = row - 1;
	pov_column_run ();
    }
    dc_yl = yl;
    dc_yh = yh;
}

void R_DrawMaskedColumn (column_t* column)
{
    int		topscreen;
    int 	bottomscreen;
    fixed_t	basetexturemid;
	
    basetexturemid = dc_texturemid;
	
    for ( ; column->topdelta != 0xff ; ) 
    {
	// calculate unclipped screen coordinates
	//  for post
	topscreen = sprtopscreen + spryscale*column->topdelta;
	bottomscreen = topscreen + spryscale*column->length;

	dc_yl = (topscreen+FRACUNIT-1)>>FRACBITS;
	dc_yh = (bottomscreen-1)>>FRACBITS;
		
	if (dc_yh >= mfloorclip[dc_x])
	    dc_yh = mfloorclip[dc_x]-1;
	if (dc_yl <= mceilingclip[dc_x])
	    dc_yl = mceilingclip[dc_x]+1;

	if (dc_yl <= dc_yh)
	{
	    dc_source = (byte *)column + 3;
	    dc_texturemid = basetexturemid - (column->topdelta<<FRACBITS);
	    // dc_source = (byte *)column + 3 - column->topdelta;

	    // Drawn by either R_DrawColumn
	    //  or (SHADOW) R_DrawFuzzColumn.
	    if (pov_sub_row >= 0)
		pov_sub_column ();	// cosmergon-pov: a thing sunk below its floor (COSMERGON.md, "Falling")
	    else
		pov_column_run ();
	}
	column = (column_t *)(  (byte *)column + column->length + 4);
    }
	
    dc_texturemid = basetexturemid;
}



//
// R_DrawVisSprite
//  mfloorclip and mceilingclip should also be set.
//
void
R_DrawVisSprite
( vissprite_t*		vis,
  int			x1,
  int			x2 )
{
    column_t*		column;
    int			texturecolumn;
    fixed_t		frac;
    patch_t*		patch;
	
	
    pov_wall_id = 0;     // cosmergon-pov: a sprite is no wall
    patch = W_CacheLumpNum (vis->patch+firstspritelump, PU_CACHE);

    dc_colormap = vis->colormap;
    
    if (vis->overlay == 1)
    {
	colfunc = R_DrawOverlayColumn;
    }
    else if (!dc_colormap)
    {
	// NULL colormap = shadow draw
	colfunc = fuzzcolfunc;
    }
    else if (vis->mobjflags & MF_TRANSLATION)
    {
	colfunc = transcolfunc;
	dc_translation = translationtables - 256 +
	    ( (vis->mobjflags & MF_TRANSLATION) >> (MF_TRANSSHIFT-8) );
    }
	
    dc_iscale = abs(vis->xiscale)>>detailshift;
    dc_texturemid = vis->texturemid;
    frac = vis->startfrac;
    spryscale = vis->scale;
    sprtopscreen = centeryfrac - FixedMul(dc_texturemid,spryscale);
    if (vis->povsub == 1)
    {
	// cosmergon-pov: the row where the floor of the thing's cell stands at the thing's depth
	const int64_t line = ((int64_t)centeryfrac - (int64_t)FixedMul(vis->povfloor - viewz, spryscale)) >> FRACBITS;

	pov_sub_row = line < 0 ? 0 : line > viewheight ? viewheight : (int)line;
    }
	
    for (dc_x=vis->x1 ; dc_x<=vis->x2 ; dc_x++, frac += vis->xiscale)
    {
	texturecolumn = frac>>FRACBITS;
#ifdef RANGECHECK
	if (texturecolumn < 0 || texturecolumn >= SHORT(patch->width))
	    I_Error ("R_DrawSpriteRange: bad texturecolumn");
#endif
	column = (column_t *) ((byte *)patch +
			       LONG(patch->columnofs[texturecolumn]));
	R_DrawMaskedColumn (column);
    }

    pov_sub_row = -1;	// cosmergon-pov
    colfunc = basecolfunc;
}



//
// R_ProjectSprite
// Generates a vissprite for a thing
//  if it might be visible.
//
void R_ProjectSprite (mobj_t* thing)
{
    fixed_t		tr_x;
    fixed_t		tr_y;
    
    fixed_t		gxt;
    fixed_t		gyt;
    
    fixed_t		tx;
    fixed_t		tz;

    fixed_t		xscale;
    
    int			x1;
    int			x2;

    spritedef_t*	sprdef;
    spriteframe_t*	sprframe;
    int			lump;
    
    unsigned		rot;
    boolean		flip;
    
    int			index;

    vissprite_t*	vis;
    
    angle_t		ang;
    fixed_t		iscale;
    
    // transform the origin point
    tr_x = thing->x - viewx;
    tr_y = thing->y - viewy;
	
    gxt = FixedMul(tr_x,viewcos); 
    gyt = -FixedMul(tr_y,viewsin);
    
    tz = gxt-gyt; 

    // thing is behind view plane?
    if (tz < pov_minz)
	return;

    // cosmergon-pov (COSMERGON.md, "Falling"): the floor of a cell that is no hole hides a thing sunk under it
    if (thing->pov_sub == 2)
	return;
    
    xscale = FixedDiv(projection, tz);
	
    gxt = -FixedMul(tr_x,viewsin); 
    gyt = FixedMul(tr_y,viewcos); 
    tx = -(gyt+gxt); 

    // too far off the side?
    // cosmergon-pov: tz up to the map diagonal (8689 units) times 4 overflows 32 bits
    // (found by UBSan via the control channel); compare in 64 bits.
    if ((int64_t) abs(tx) > ((int64_t) tz << 2))
	return;
    
    // decide which patch to use for sprite relative to player
#ifdef RANGECHECK
    if ((unsigned int) thing->sprite >= (unsigned int) numsprites)
	{ // cosmergon: a missing picture is not drawn, it never ends the view
	  return; }
#endif
    sprdef = &sprites[thing->sprite];
#ifdef RANGECHECK
    if ( (thing->frame&FF_FRAMEMASK) >= sprdef->numframes )
	{ // cosmergon: a missing picture is not drawn, it never ends the view
	  return; }
#endif
    sprframe = &sprdef->spriteframes[ thing->frame & FF_FRAMEMASK];

    if (sprframe->rotate)
    {
	// choose a different rotation based on player view
	ang = R_PointToAngle (thing->x, thing->y);
	rot = (ang-thing->angle+(unsigned)(ANG45/2)*9)>>29;
	lump = sprframe->lump[rot];
	flip = (boolean)sprframe->flip[rot];
    }
    else
    {
	// use single rotation for all views
	lump = sprframe->lump[0];
	flip = (boolean)sprframe->flip[0];
    }
    
    // calculate edges of the shape
    tx -= spriteoffset[lump];	
    x1 = (centerxfrac + FixedMul (tx,xscale) ) >>FRACBITS;

    // off the right side?
    if (x1 > viewwidth)
	return;
    
    tx +=  spritewidth[lump];
    x2 = ((centerxfrac + FixedMul (tx,xscale) ) >>FRACBITS) - 1;

    // off the left side
    if (x2 < 0)
	return;
    
    // store information in a vissprite
    vis = R_NewVisSprite ();
    vis->overlay = 0;
    vis->povsub = thing->pov_sub;	// cosmergon-pov
    vis->povfloor = thing->pov_sub == 1 ? thing->subsector->sector->floorheight : 0;	// (the muzzle flash is in no sector)
    vis->mobjflags = thing->flags;
    vis->scale = xscale<<detailshift;
    vis->gx = thing->x;
    vis->gy = thing->y;
    vis->gz = thing->z;
    vis->gzt = thing->z + spritetopoffset[lump];
    vis->texturemid = vis->gzt - viewz;
    vis->x1 = x1 < 0 ? 0 : x1;
    vis->x2 = x2 >= viewwidth ? viewwidth-1 : x2;	
    iscale = FixedDiv (FRACUNIT, xscale);

    if (flip)
    {
	vis->startfrac = spritewidth[lump]-1;
	vis->xiscale = -iscale;
    }
    else
    {
	vis->startfrac = 0;
	vis->xiscale = iscale;
    }

    if (vis->x1 > x1)
	vis->startfrac += vis->xiscale*(vis->x1-x1);
    vis->patch = lump;
    
    // get light level
    if (thing->flags & MF_SHADOW)
    {
	// shadow draw
	vis->colormap = NULL;
    }
    else if (fixedcolormap)
    {
	// fixed map
	vis->colormap = fixedcolormap;
    }
    else if (thing->frame & FF_FULLBRIGHT)
    {
	// full bright
	vis->colormap = colormaps;
    }
    
    else
    {
	// diminished light
	index = R_LightIndex(xscale, LIGHTSCALESHIFT-detailshift);

	if (index >= MAXLIGHTSCALE) 
	    index = MAXLIGHTSCALE-1;

	vis->colormap = spritelights[index];
    }	
}




// cosmergon-pov (COSMERGON.md, "Walking and fighting"): the small sprites of a shot, `PUFF` frames A, B (the muzzle flash) and C
// (the colour of the trace). Both are overlays: pov_control.c puts them on the picture after the outline pass.
//
// The muzzle flash is an ordinary sprite projected from a mobj that is in no sector.
void R_ProjectFlash (fixed_t x, fixed_t y, fixed_t z, int frame)
{
    static mobj_t	flash;
    vissprite_t*	before = vissprite_p;

    memset (&flash, 0, sizeof(flash));
    flash.x = x;
    flash.y = y;
    flash.z = z;
    flash.sprite = SPR_PUFF;
    flash.frame = frame | FF_FULLBRIGHT;
    R_ProjectSprite (&flash);
    if (vissprite_p != before)
	(vissprite_p-1)->overlay = 1;
}

// A point of the world on the picture: x and y in points (fractions kept), the scale of the engine; 0 when it is behind the view.
static int R_ProjectPoint (fixed_t wx, fixed_t wy, fixed_t wz, double* sx, double* sy, fixed_t* xscale)
{
    fixed_t	tr_x = wx - viewx;
    fixed_t	tr_y = wy - viewy;
    fixed_t	tz = FixedMul(tr_x,viewcos) + FixedMul(tr_y,viewsin);
    fixed_t	tx;

    if (tz < pov_minz)
	return 0;
    *xscale = FixedDiv (projection, tz);
    tx = -(FixedMul(tr_y,viewcos) - FixedMul(tr_x,viewsin));
    *sx = ((double)centerxfrac + (double)tx * (double)*xscale / FRACUNIT) / FRACUNIT;
    *sy = ((double)centeryfrac - (double)(wz - viewz) * (double)*xscale / FRACUNIT) / FRACUNIT;
    return 1;
}

// A piece of the trace of a shot: the straight line from one point of the world to another, POV_TRACE_WIDTH points wide on the picture.
// A straight line of the world is a straight line on the picture, so two projected ends are all it takes; it is drawn
// (R_DrawTraceLine) after the walls and sprites in front of it have clipped it like a sprite. The piece is short (a vissprite
// has one depth for the clipping), the trace is several of them.
void R_ProjectTrace (fixed_t x0, fixed_t y0, fixed_t z0, fixed_t x1, fixed_t y1, fixed_t z1, int frame)
{
    double		ax, ay, bx, by;
    fixed_t		sa, sb;
    int			lo, hi;
    vissprite_t*	vis;
    spriteframe_t*	sprframe;

    if (!R_ProjectPoint (x0, y0, z0, &ax, &ay, &sa) || !R_ProjectPoint (x1, y1, z1, &bx, &by, &sb))
	return;
    lo = (int)floor (ax < bx ? ax : bx);
    hi = (int)floor (ax < bx ? bx : ax);
    if (hi < 0 || lo >= viewwidth)
	return;
    if (lo < 0)
	lo = 0;
    if (hi >= viewwidth)
	hi = viewwidth - 1;
    lo -= POV_TRACE_WIDTH / 2;		// the line is widened across its direction: the clipping arrays cover the points of the widening
    hi += POV_TRACE_WIDTH / 2;
    if (lo < 0)
	lo = 0;
    if (hi >= viewwidth)
	hi = viewwidth - 1;
    sprframe = &sprites[SPR_PUFF].spriteframes[frame];
    vis = R_NewVisSprite ();
    vis->overlay = 2;
    vis->mobjflags = 0;
    vis->x1 = lo;
    vis->x2 = hi;
    vis->gx = (x0 >> 1) + (x1 >> 1);
    vis->gy = (y0 >> 1) + (y1 >> 1);
    vis->gz = z0 < z1 ? z0 : z1;
    vis->gzt = z0 < z1 ? z1 : z0;
    vis->scale = (sa >> 1) + (sb >> 1);
    vis->patch = sprframe->lump[0];
    vis->colormap = colormaps;
    vis->lx0 = ax;
    vis->ly0 = ay;
    vis->lx1 = bx;
    vis->ly1 = by;
}

// The line of an overlay piece, clipped by the arrays of R_DrawSprite (mfloorclip, mceilingclip): in each column one point
// where the line is flatter than 45 degrees, else the run of points it crosses in that column.
static void R_DrawTraceLine (vissprite_t* spr)
{
    patch_t*	patch = W_CacheLumpNum (spr->patch+firstspritelump, PU_CACHE);
    const byte	colour = spr->colormap[*((byte *)patch + LONG(patch->columnofs[0]) + 3)];
    const double dx = spr->lx1 - spr->lx0;
    const double dy = spr->ly1 - spr->ly0;
    extern int	columnofs[];
    const int	half = POV_TRACE_WIDTH / 2;
    int		x, first, last;

    // the columns the line itself crosses (x1..x2 also hold the points of the widening)
    first = (int)floor (spr->lx0 < spr->lx1 ? spr->lx0 : spr->lx1);
    last = (int)floor (spr->lx0 < spr->lx1 ? spr->lx1 : spr->lx0);
    if (first < 0)
	first = 0;
    if (last >= viewwidth)
	last = viewwidth - 1;
    for (x = first ; x <= last ; x++)
    {
	double	t0 = 0.0, t1 = 1.0, y0, y1;
	int	r0, r1, row, col, wide;

	if (dx != 0.0)
	{
	    double ta = (x - spr->lx0) / dx;
	    double tb = (x + 1 - spr->lx0) / dx;

	    if (ta > tb)
	    {
		const double swap = ta;

		ta = tb;
		tb = swap;
	    }
	    t0 = ta > 0.0 ? ta : 0.0;
	    t1 = tb < 1.0 ? tb : 1.0;
	    if (t0 > t1)
		continue;
	}
	y0 = spr->ly0 + dy * t0;
	y1 = spr->ly0 + dy * t1;
	if (y0 > y1)
	{
	    const double swap = y0;

	    y0 = y1;
	    y1 = swap;
	}
	if (y1 - y0 <= 1.0)
	    r0 = r1 = (int)floor ((y0 + y1) * 0.5);
	else
	{
	    r0 = (int)floor (y0);
	    r1 = (int)floor (y1);
	}
	// a column of one row is flat: five points across (vertical); a run of rows is steep: five points across (horizontal)
	wide = r0 == r1;
	if (wide)
	{
	    r0 -= half;
	    r1 += half;
	}
	for (row = r0 ; row <= r1 ; row++)
	{
	    for (col = wide ? x : x - half ; col <= (wide ? x : x + half) ; col++)
	    {
		int p;

		if (col < spr->x1 || col > spr->x2 || col < 0 || col >= viewwidth)
		    continue;
		if (row <= mceilingclip[col] || row >= mfloorclip[col] || row < 0 || row >= viewheight)
		    continue;
		p = row * pov_stride + columnofs[col];
		if (pov_over[p] == 0 && pov_over_n < POV_OVER_MAX)
		    pov_over_list[pov_over_n++] = p;
		pov_over[p] = (unsigned short)(colour + 1);
	    }
	}
    }
}

//
// R_AddSprites
// During BSP traversal, this adds sprites by sector.
//
void R_AddSprites (sector_t* sec)
{
    mobj_t*		thing;
    int			lightnum;

    // BSP is traversed by subsector.
    // A sector might have been split into several
    //  subsectors during BSP building.
    // Thus we check whether its already added.
    if (sec->validcount == validcount)
	return;		

    // Well, now it will be done.
    sec->validcount = validcount;
	
    lightnum = (sec->lightlevel >> LIGHTSEGSHIFT)+extralight;

    if (lightnum < 0)		
	spritelights = scalelight[0];
    else if (lightnum >= LIGHTLEVELS)
	spritelights = scalelight[LIGHTLEVELS-1];
    else
	spritelights = scalelight[lightnum];

    // Handle all things in sector.
    for (thing = sec->thinglist ; thing ; thing = thing->snext)
	R_ProjectSprite (thing);
}


//
// R_DrawPSprite
//
void R_DrawPSprite (pspdef_t* psp)
{
    fixed_t		tx;
    int			x1;
    int			x2;
    spritedef_t*	sprdef;
    spriteframe_t*	sprframe;
    int			lump;
    boolean		flip;
    vissprite_t*	vis;
    vissprite_t		avis;
    
    // decide which patch to use
#ifdef RANGECHECK
    if ( (unsigned)psp->state->sprite >= (unsigned int) numsprites)
	{ // cosmergon: a missing picture is not drawn, it never ends the view
	  return; }
#endif
    sprdef = &sprites[psp->state->sprite];
#ifdef RANGECHECK
    if ( (psp->state->frame & FF_FRAMEMASK)  >= sprdef->numframes)
	{ // cosmergon: a missing picture is not drawn, it never ends the view
	  return; }
#endif
    sprframe = &sprdef->spriteframes[ psp->state->frame & FF_FRAMEMASK ];

    lump = sprframe->lump[0];
    flip = (boolean)sprframe->flip[0];
    
    // calculate edges of the shape
    tx = psp->sx-160*FRACUNIT;
	
    tx -= spriteoffset[lump];	
    x1 = (centerxfrac + FixedMul (tx,pspritescale) ) >>FRACBITS;

    // off the right side
    if (x1 > viewwidth)
	return;		

    tx +=  spritewidth[lump];
    x2 = ((centerxfrac + FixedMul (tx, pspritescale) ) >>FRACBITS) - 1;

    // off the left side
    if (x2 < 0)
	return;
    
    // store information in a vissprite
    vis = &avis;
    vis->mobjflags = 0;
    vis->texturemid = (BASEYCENTER<<FRACBITS)+FRACUNIT/2-(psp->sy-spritetopoffset[lump]);
    vis->x1 = x1 < 0 ? 0 : x1;
    vis->x2 = x2 >= viewwidth ? viewwidth-1 : x2;	
    vis->scale = pspritescale<<detailshift;
    
    if (flip)
    {
	vis->xiscale = -pspriteiscale;
	vis->startfrac = spritewidth[lump]-1;
    }
    else
    {
	vis->xiscale = pspriteiscale;
	vis->startfrac = 0;
    }
    
    if (vis->x1 > x1)
	vis->startfrac += vis->xiscale*(vis->x1-x1);

    vis->patch = lump;

    if (viewplayer->powers[pw_invisibility] > 4*32
	|| viewplayer->powers[pw_invisibility] & 8)
    {
	// shadow draw
	vis->colormap = NULL;
    }
    else if (fixedcolormap)
    {
	// fixed color
	vis->colormap = fixedcolormap;
    }
    else if (psp->state->frame & FF_FULLBRIGHT)
    {
	// full bright
	vis->colormap = colormaps;
    }
    else
    {
	// local light
	vis->colormap = spritelights[MAXLIGHTSCALE-1];
    }
	
    R_DrawVisSprite (vis, vis->x1, vis->x2);
}



//
// R_DrawPlayerSprites
//
void R_DrawPlayerSprites (void)
{
    int		i;
    int		lightnum;
    pspdef_t*	psp;
    
    // get light level
    lightnum =
	(viewplayer->mo->subsector->sector->lightlevel >> LIGHTSEGSHIFT) 
	+extralight;

    if (lightnum < 0)		
	spritelights = scalelight[0];
    else if (lightnum >= LIGHTLEVELS)
	spritelights = scalelight[LIGHTLEVELS-1];
    else
	spritelights = scalelight[lightnum];
    
    // clip to screen bounds
    mfloorclip = screenheightarray;
    mceilingclip = negonearray;
    
    // add all active psprites
    for (i=0, psp=viewplayer->psprites;
	 i<NUMPSPRITES;
	 i++,psp++)
    {
	if (psp->state)
	    R_DrawPSprite (psp);
    }
}




//
// R_SortVisSprites
//
vissprite_t	vsprsortedhead;


void R_SortVisSprites (void)
{
    int			i;
    int			count;
    vissprite_t*	ds;
    vissprite_t*	best;
    vissprite_t		unsorted;
    fixed_t		bestscale;

    count = vissprite_p - vissprites;
	
    unsorted.next = unsorted.prev = &unsorted;

    if (!count)
	return;
		
    for (ds=vissprites ; ds<vissprite_p ; ds++)
    {
	ds->next = ds+1;
	ds->prev = ds-1;
    }
    
    vissprites[0].prev = &unsorted;
    unsorted.next = &vissprites[0];
    (vissprite_p-1)->next = &unsorted;
    unsorted.prev = vissprite_p-1;
    
    // pull the vissprites out by scale

    vsprsortedhead.next = vsprsortedhead.prev = &vsprsortedhead;
    for (i=0 ; i<count ; i++)
    {
	bestscale = INT_MAX;
        best = unsorted.next;
	for (ds=unsorted.next ; ds!= &unsorted ; ds=ds->next)
	{
	    if (ds->scale < bestscale)
	    {
		bestscale = ds->scale;
		best = ds;
	    }
	}
	best->next->prev = best->prev;
	best->prev->next = best->next;
	best->next = &vsprsortedhead;
	best->prev = vsprsortedhead.prev;
	vsprsortedhead.prev->next = best;
	vsprsortedhead.prev = best;
    }
}



//
// R_DrawSprite
//
static short		clipbot[POV_MAX_W];
static short		cliptop[POV_MAX_W];
void R_DrawSprite (vissprite_t* spr)
{
    drawseg_t*		ds;
    int			x;
    int			r1;
    int			r2;
    fixed_t		scale;
    fixed_t		lowscale;
    int			silhouette;
		
    for (x = spr->x1 ; x<=spr->x2 ; x++)
	clipbot[x] = cliptop[x] = -2;
    
    // Scan drawsegs from end to start for obscuring segs.
    // The first drawseg that has a greater scale
    //  is the clip seg.
    for (ds=ds_p-1 ; ds >= drawsegs ; ds--)
    {
	// determine if the drawseg obscures the sprite
	if (ds->x1 > spr->x2
	    || ds->x2 < spr->x1
	    || (!ds->silhouette
		&& !ds->maskedtexturecol) )
	{
	    // does not cover sprite
	    continue;
	}
			
	r1 = ds->x1 < spr->x1 ? spr->x1 : ds->x1;
	r2 = ds->x2 > spr->x2 ? spr->x2 : ds->x2;

	if (ds->scale1 > ds->scale2)
	{
	    lowscale = ds->scale2;
	    scale = ds->scale1;
	}
	else
	{
	    lowscale = ds->scale1;
	    scale = ds->scale2;
	}
		
	if (scale < spr->scale
	    || ( lowscale < spr->scale
		 && !R_PointOnSegSide (spr->gx, spr->gy, ds->curline) ) )
	{
	    // masked mid texture?
	    if (ds->maskedtexturecol)	
		R_RenderMaskedSegRange (ds, r1, r2);
	    // seg is behind sprite
	    continue;			
	}

	
	// clip this piece of the sprite
	silhouette = ds->silhouette;
	
	if (spr->gz >= ds->bsilheight)
	    silhouette &= ~SIL_BOTTOM;

	if (spr->gzt <= ds->tsilheight)
	    silhouette &= ~SIL_TOP;
			
	if (silhouette == 1)
	{
	    // bottom sil
	    for (x=r1 ; x<=r2 ; x++)
		if (clipbot[x] == -2)
		    clipbot[x] = ds->sprbottomclip[x];
	}
	else if (silhouette == 2)
	{
	    // top sil
	    for (x=r1 ; x<=r2 ; x++)
		if (cliptop[x] == -2)
		    cliptop[x] = ds->sprtopclip[x];
	}
	else if (silhouette == 3)
	{
	    // both
	    for (x=r1 ; x<=r2 ; x++)
	    {
		if (clipbot[x] == -2)
		    clipbot[x] = ds->sprbottomclip[x];
		if (cliptop[x] == -2)
		    cliptop[x] = ds->sprtopclip[x];
	    }
	}
		
    }
    
    // all clipping has been performed, so draw the sprite

    // check for unclipped columns
    for (x = spr->x1 ; x<=spr->x2 ; x++)
    {
	if (clipbot[x] == -2)		
	    clipbot[x] = viewheight;

	if (cliptop[x] == -2)
	    cliptop[x] = -1;
    }
		
    mfloorclip = clipbot;
    mceilingclip = cliptop;
    if (spr->overlay == 2)
    {
	R_DrawTraceLine (spr);
	return;
    }
    R_DrawVisSprite (spr, spr->x1, spr->x2);
}




//
// R_DrawMasked
//
void R_DrawMasked (void)
{
    vissprite_t*	spr;
    drawseg_t*		ds;
	
#ifdef POV_VIEW_ONLY
    if (pov_over_on)
	POV_FightSprites ();	// cosmergon-pov: the flash and the trace of the shots
#endif
    R_SortVisSprites ();

    if (vissprite_p > vissprites)
    {
	// draw all vissprites back to front
	for (spr = vsprsortedhead.next ;
	     spr != &vsprsortedhead ;
	     spr=spr->next)
	{
	    
	    R_DrawSprite (spr);
	}
    }
    
    // render any remaining masked mid textures
    for (ds=ds_p-1 ; ds >= drawsegs ; ds--)
	if (ds->maskedtexturecol)
	    R_RenderMaskedSegRange (ds, ds->x1, ds->x2);
    
    // draw the psprites on top of everything
    //  but does not draw on side views
    if (!viewangleoffset)		
    {
	// cosmergon-pov: the control channel shows no weapon
#ifdef POV_VIEW_ONLY
	if (!POV_ControlEnabled ())
#endif
	    R_DrawPlayerSprites ();
    }
}



