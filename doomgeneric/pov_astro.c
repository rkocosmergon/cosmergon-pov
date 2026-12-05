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
// cosmergon-pov: the sun and the moon in the sky of a place. See pov_astro.h and COSMERGON.md.
//
// Formulas from textbooks and from NOAA only (no code of another program was read or copied):
//   - sun: NOAA Global Monitoring Laboratory, "Solar Calculation Details" (the spreadsheet's columns), which is
//     Meeus, "Astronomical Algorithms", 2nd ed., ch. 25 (low accuracy), ch. 12 (sidereal time), ch. 13 (coordinates);
//   - moon: Meeus ch. 47 (periodic terms of longitude, latitude and distance, cut to the terms over 0.01 degrees),
//     ch. 40 (the parallax: the observer is not at the centre of the earth), ch. 48 (the phase).
// Time: UT is taken for the dynamical time (the difference, about a minute, moves the moon by 0.01 degrees).

#include <math.h>

#include "pov_astro.h"

#define D2R (M_PI / 180.0)
#define R2D (180.0 / M_PI)

typedef struct
{
    double ra, dec;         // radians, of date
    double eqtime;          // equation of time, minutes
    double dist;            // astronomical units
} sun_eq_t;

static double jd_of(double unix_s)
{
    return unix_s / 86400.0 + 2440587.5;
}

static double wrap360(double d)
{
    d = fmod(d, 360.0);
    return d < 0.0 ? d + 360.0 : d;
}

// NOAA: geometric mean longitude, anomaly, equation of the centre, apparent longitude, obliquity, then right ascension,
// declination and the equation of time. T in Julian centuries since J2000.0.
static void sun_eq(double t, sun_eq_t *s)
{
    const double l0 = wrap360(280.46646 + t * (36000.76983 + t * 0.0003032));
    const double m = 357.52911 + t * (35999.05029 - 0.0001537 * t);
    const double e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t);
    const double c = sin(m * D2R) * (1.914602 - t * (0.004817 + 0.000014 * t))
                   + sin(2.0 * m * D2R) * (0.019993 - 0.000101 * t) + sin(3.0 * m * D2R) * 0.000289;
    const double true_long = l0 + c, true_anom = m + c;
    const double omega = 125.04 - 1934.136 * t;
    const double app_long = true_long - 0.00569 - 0.00478 * sin(omega * D2R);
    const double eps0 = 23.0 + (26.0 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60.0) / 60.0;
    const double eps = (eps0 + 0.00256 * cos(omega * D2R)) * D2R;
    const double y = tan(eps / 2.0) * tan(eps / 2.0);

    s->dist = 1.000001018 * (1.0 - e * e) / (1.0 + e * cos(true_anom * D2R));
    s->ra = atan2(cos(eps) * sin(app_long * D2R), cos(app_long * D2R));
    s->dec = asin(sin(eps) * sin(app_long * D2R));
    s->eqtime = 4.0 * R2D * (y * sin(2.0 * l0 * D2R) - 2.0 * e * sin(m * D2R)
                             + 4.0 * e * y * sin(m * D2R) * cos(2.0 * l0 * D2R)
                             - 0.5 * y * y * sin(4.0 * l0 * D2R) - 1.25 * e * e * sin(2.0 * m * D2R));
}

// The sun's right ascension and declination (degrees) and distance (AU) at a Julian date: for the tests (Meeus example 25.a).
void POV_AstroSunEq(double jd, double *ra, double *dec, double *dist)
{
    sun_eq_t s;

    sun_eq((jd - 2451545.0) / 36525.0, &s);
    *ra = wrap360(s.ra * R2D);
    *dec = s.dec * R2D;
    *dist = s.dist;
}

// Hour angle H (degrees) and declination -> world azimuth (0 = east, counter-clockwise) and elevation.
static void horizontal(double lat_r, double dec_r, double h_r, double *az, double *el)
{
    const double sin_el = sin(lat_r) * sin(dec_r) + cos(lat_r) * cos(dec_r) * cos(h_r);
    // azimuth from the north, clockwise (the NOAA convention): the angle from the south plus 180
    const double az_north = atan2(sin(h_r), cos(h_r) * sin(lat_r) - tan(dec_r) * cos(lat_r)) + M_PI;

    *el = asin(sin_el > 1.0 ? 1.0 : (sin_el < -1.0 ? -1.0 : sin_el)) * R2D;
    *az = wrap360(90.0 - az_north * R2D);
}

void POV_AstroSun(double unix_s, double lat, double lon, double *az, double *el, int *rising)
{
    sun_eq_t s;
    double minutes, tst, h;

    sun_eq((jd_of(unix_s) - 2451545.0) / 36525.0, &s);
    minutes = fmod(unix_s, 86400.0) / 60.0;
    if (minutes < 0.0)
    {
        minutes += 1440.0;
    }
    tst = fmod(minutes + s.eqtime + 4.0 * lon + 5760.0, 1440.0);        // true solar time, minutes
    h = tst / 4.0 - 180.0;                                              // hour angle, degrees; negative before noon
    horizontal(lat * D2R, s.dec, h * D2R, az, el);
    *rising = h < 0.0;
}

// ---------------------------------------------------------------------------------------
// The moon (Meeus ch. 47, table 47.A cut to the larger terms)
// ---------------------------------------------------------------------------------------
// Multipliers of D, M, M', F; the coefficient of sin in longitude (1e-6 degree) and of cos in distance (1e-3 km).
static const struct { signed char d, m, mp, f; int l, r; } s_lr[] = {
    { 0, 0, 1, 0, 6288774, -20905355 }, { 2, 0, -1, 0, 1274027, -3699111 }, { 2, 0, 0, 0, 658314, -2955968 },
    { 0, 0, 2, 0, 213618, -569925 },    { 0, 1, 0, 0, -185116, 48888 },     { 0, 0, 0, 2, -114332, -3149 },
    { 2, 0, -2, 0, 58793, 246158 },     { 2, -1, -1, 0, 57066, -152138 },   { 2, 0, 1, 0, 53322, -170733 },
    { 2, -1, 0, 0, 45758, -204586 },    { 0, 1, -1, 0, -40923, -129620 },   { 1, 0, 0, 0, -34720, 108743 },
    { 0, 1, 1, 0, -30383, 104755 },     { 2, 0, 0, -2, 15327, 10321 },      { 0, 0, 1, 2, -12528, 0 },
    { 0, 0, 1, -2, 10980, 79661 },      { 4, 0, -1, 0, 10675, -34782 },     { 0, 0, 3, 0, 10034, -23210 },
    { 4, 0, -2, 0, 8548, -21636 },      { 2, 1, -1, 0, -7888, 24208 },      { 2, 1, 0, 0, -6766, 30824 },
    { 1, 0, -1, 0, -5163, -8379 },      { 1, 1, 0, 0, 4987, -16675 },       { 2, -1, 1, 0, 4036, -12831 },
    { 2, 0, 2, 0, 3994, -10445 },       { 4, 0, 0, 0, 3861, -11650 },       { 2, 0, -3, 0, 3665, 14403 },
    { 0, 1, -2, 0, -2689, -7003 },      { 2, 0, -1, 2, -2602, 0 },          { 2, -1, -2, 0, 2390, 10056 },
    { 1, 0, 1, 0, -2348, 6322 },        { 2, -2, 0, 0, 2236, -9884 },
};
// Latitude: multipliers of D, M, M', F and the coefficient of sin (1e-6 degree).
static const struct { signed char d, m, mp, f; int b; } s_b[] = {
    { 0, 0, 0, 1, 5128122 }, { 0, 0, 1, 1, 280602 },  { 0, 0, 1, -1, 277693 }, { 2, 0, 0, -1, 173237 },
    { 2, 0, -1, 1, 55413 },  { 2, 0, -1, -1, 46271 }, { 2, 0, 0, 1, 32573 },   { 0, 0, 2, 1, 17198 },
    { 2, 0, 1, -1, 9266 },   { 0, 0, 2, -1, 8822 },   { 2, -1, 0, -1, 8216 },  { 2, 0, -2, -1, 4324 },
    { 2, 0, 1, 1, 4200 },    { 2, 1, 0, -1, -3359 },  { 2, -1, -1, 1, 2463 },  { 2, -1, 0, 1, 2211 },
    { 2, -1, -1, -1, 2065 }, { 0, 1, -1, -1, -1870 }, { 4, 0, -1, -1, 1828 },  { 0, 1, 0, 1, -1794 },
    { 0, 0, 0, 3, -1749 },   { 0, 1, -1, 1, -1565 },  { 1, 0, 0, 1, -1491 },   { 0, 1, 1, 1, -1475 },
    { 0, 1, 1, -1, -1410 },  { 0, 1, 0, -1, -1344 },  { 1, 0, 0, -1, -1335 },  { 0, 0, 3, 1, 1107 },
};

// Ecliptic longitude and latitude of the moon (degrees, apparent: nutation in longitude added) and its distance (km), geocentric.
void POV_AstroMoonEcl(double jd, double *lon, double *lat, double *dist)
{
    const double t = (jd - 2451545.0) / 36525.0;
    const double lp = wrap360(218.3164477 + 481267.88123421 * t - 0.0015786 * t * t + t * t * t / 538841.0 - t * t * t * t / 65194000.0);
    const double d = wrap360(297.8501921 + 445267.1114034 * t - 0.0018819 * t * t + t * t * t / 545868.0 - t * t * t * t / 113065000.0);
    const double m = wrap360(357.5291092 + 35999.0502909 * t - 0.0001536 * t * t + t * t * t / 24490000.0);
    const double mp = wrap360(134.9633964 + 477198.8675055 * t + 0.0087414 * t * t + t * t * t / 69699.0 - t * t * t * t / 14712000.0);
    const double f = wrap360(93.2720950 + 483202.0175233 * t - 0.0036539 * t * t - t * t * t / 3526000.0 + t * t * t * t / 863310000.0);
    const double a1 = wrap360(119.75 + 131.849 * t), a2 = wrap360(53.09 + 479264.290 * t), a3 = wrap360(313.45 + 481266.484 * t);
    const double e = 1.0 - 0.002516 * t - 0.0000074 * t * t;
    double sl = 0.0, sr = 0.0, sb = 0.0;
    unsigned i;

    for (i = 0; i < sizeof(s_lr) / sizeof(s_lr[0]); i++)
    {
        const double arg = (s_lr[i].d * d + s_lr[i].m * m + s_lr[i].mp * mp + s_lr[i].f * f) * D2R;
        const double ef = s_lr[i].m == 0 ? 1.0 : (s_lr[i].m == 2 || s_lr[i].m == -2 ? e * e : e);

        sl += ef * s_lr[i].l * sin(arg);
        sr += ef * s_lr[i].r * cos(arg);
    }
    for (i = 0; i < sizeof(s_b) / sizeof(s_b[0]); i++)
    {
        const double arg = (s_b[i].d * d + s_b[i].m * m + s_b[i].mp * mp + s_b[i].f * f) * D2R;
        const double ef = s_b[i].m == 0 ? 1.0 : (s_b[i].m == 2 || s_b[i].m == -2 ? e * e : e);

        sb += ef * s_b[i].b * sin(arg);
    }
    sl += 3958.0 * sin(a1 * D2R) + 1962.0 * sin((lp - f) * D2R) + 318.0 * sin(a2 * D2R);
    sb += -2235.0 * sin(lp * D2R) + 382.0 * sin(a3 * D2R) + 175.0 * sin((a1 - f) * D2R) + 175.0 * sin((a1 + f) * D2R)
          + 127.0 * sin((lp - mp) * D2R) - 115.0 * sin((lp + mp) * D2R);
    *lon = wrap360(lp + sl / 1000000.0 - 0.00478 * sin((125.04 - 1934.136 * t) * D2R));     // + the main term of the nutation
    *lat = sb / 1000000.0;
    *dist = 385000.56 + sr / 1000.0;
}

void POV_AstroMoon(double unix_s, double lat, double lon, double *az, double *el, double *lit, double *phase_angle)
{
    const double jd = jd_of(unix_s), t = (jd - 2451545.0) / 36525.0;
    const double eps = (23.0 + (26.0 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60.0) / 60.0
                        + 0.00256 * cos((125.04 - 1934.136 * t) * D2R)) * D2R;
    double ml, mb, md, ra, dec, theta, h, hp, dra, sinpi, u, rho_s, rho_c, dec_t;
    sun_eq_t s;
    double psi, inc, sun_km;

    POV_AstroMoonEcl(jd, &ml, &mb, &md);
    ml *= D2R;
    mb *= D2R;
    ra = atan2(sin(ml) * cos(eps) - tan(mb) * sin(eps), cos(ml));
    dec = asin(sin(mb) * cos(eps) + cos(mb) * sin(eps) * sin(ml));

    // the phase (ch. 48): elongation from the sun's place, the phase angle from the two distances
    sun_eq(t, &s);
    sun_km = s.dist * 149597870.7;
    psi = acos(sin(dec) * sin(s.dec) + cos(dec) * cos(s.dec) * cos(ra - s.ra));
    inc = atan2(sun_km * sin(psi), md - sun_km * cos(psi));
    *phase_angle = inc * R2D;
    *lit = (1.0 + cos(inc)) / 2.0;

    // sidereal time at Greenwich (ch. 12), the local hour angle, the parallax of an observer on the surface (ch. 40)
    theta = wrap360(280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * t * t - t * t * t / 38710000.0);
    h = (theta + lon) * D2R - ra;
    sinpi = 6378.14 / md;
    u = atan(0.99664719 * tan(lat * D2R));
    rho_s = 0.99664719 * sin(u);
    rho_c = cos(u);
    dra = atan2(-rho_c * sinpi * sin(h), cos(dec) - rho_c * sinpi * cos(h));
    dec_t = atan2((sin(dec) - rho_s * sinpi) * cos(dra), cos(dec) - rho_c * sinpi * cos(h));
    hp = h - dra;
    horizontal(lat * D2R, dec_t, hp, az, el);
}
