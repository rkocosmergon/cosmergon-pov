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
// cosmergon-pov: where the sun and the moon stand (COSMERGON.md, "The sky and the shadows follow the clock").
// Pure functions of the time and the place: no state, nothing but <math.h>. Standing alone so that a test can build it.
//
// Axes: this file speaks the WORLD's axes (COSMERGON.md "Lines": 0 degrees = east, counter-clockwise, north = 90).
// The NOAA azimuth (from north, clockwise) is 90 - az, mod 360. Elevation in degrees over the horizon.

#ifndef POV_ASTRO_H
#define POV_ASTRO_H

// Hamburg, Germany: the place a program has until a `place` line says another.
#define POV_ASTRO_LAT_DEFAULT  53.5511
#define POV_ASTRO_LON_DEFAULT   9.9937

// Unix time (seconds, UTC), latitude (north positive), longitude (east positive), all degrees.
// Sun: NOAA's solar calculator (Meeus, "Astronomical Algorithms", ch. 25 low accuracy), no refraction; within 0.5 degrees.
// *rising is 1 before the sun's noon (hour angle under 0), 0 after.
void POV_AstroSun(double unix_s, double lat, double lon, double *az, double *el, int *rising);

// Moon: Meeus ch. 47 cut to its main terms, ch. 40 parallax (topocentric), within 1 degree.
// *lit is the illuminated share of the disc 0..1, *phase_angle the angle sun - moon - earth in degrees (0 full, 180 new).
void POV_AstroMoon(double unix_s, double lat, double lon, double *az, double *el, double *lit, double *phase_angle);

// The parts the tests hold against published values (Meeus examples 25.a and 47.a): the sun's right ascension and declination
// (degrees) and distance (AU) at a Julian date; the moon's apparent ecliptic longitude, latitude (degrees) and distance (km).
void POV_AstroSunEq(double jd, double *ra, double *dec, double *dist);
void POV_AstroMoonEcl(double jd, double *lon, double *lat, double *dist);

#endif
