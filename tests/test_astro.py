# Copyright (C) 2026 RKO Consult UG (haftungsbeschraenkt)
# SPDX-License-Identifier: GPL-2.0-or-later
"""Tests of the sun and the moon (doomgeneric/pov_astro.c, the lines `clock` and `place`, the sky that follows them;
COSMERGON.md, "The sky and the shadows follow the clock"; cos20 #1039, packages P1 and P2).

    python3 -m unittest tests.test_astro

Standard library only. The C functions are built on their own (pov_astro.c needs nothing but <math.h>) and held against

  * the NOAA solar calculator, written out here a second time in Python (NOAA Global Monitoring Laboratory, "Solar Calculation
    Details", the columns of the spreadsheet; the azimuth from the arc cosine of the zenith formula, which the C code does not
    use: it takes the arc tangent),
  * the published examples of Jean Meeus, "Astronomical Algorithms", 2nd ed.: 25.a (the sun, 13 October 1992), 47.a (the moon,
    12 April 1992), 49.a (the new moon of 18 February 1977),
  * the moon's topocentric place, derived here once more as vectors (the moon's vector minus the observer's, rotated into the
    horizon) where the C code uses the formulas of chapter 40.
"""

import calendar
import hashlib
import math
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import make_map  # noqa: E402
import make_theme  # noqa: E402
import theme_day  # noqa: E402
from tests import test_control as tc  # noqa: E402
from tests import test_sky as ts  # noqa: E402

HAMBURG = (53.5511, 9.9937)
SYDNEY = (-33.8688, 151.2093)
WORK = tempfile.TemporaryDirectory()
HARNESS = os.path.join(WORK.name, "astro")


def ensure_sky_work():
    """tests.test_sky's map and themes (it cleans them up at the end of its own module: make them again if they are gone)."""
    if not os.path.isdir(ts.WORK.name):
        ts.WORK = tempfile.TemporaryDirectory()
        ts.MAP = os.path.join(ts.WORK.name, "flat.wad")
    if not os.path.exists(ts.MAP):
        ts.setUpModule()


def setUpModule():
    ensure_sky_work()
    build_harness()


def build_harness():
    if os.path.exists(HARNESS):
        return
    src = os.path.join(WORK.name, "main.c")
    with open(src, "w") as handle:
        handle.write(r"""
#include <stdio.h>
#include <stdlib.h>
#include "pov_astro.h"
int main(void) {
    char kind[16]; double t, lat, lon;
    while (scanf("%15s %lf %lf %lf", kind, &t, &lat, &lon) == 4) {
        double a, b, c, d; int r;
        if (kind[0] == 's') { POV_AstroSun(t, lat, lon, &a, &b, &r); printf("%.9f %.9f %d\n", a, b, r); }
        else if (kind[0] == 'm') { POV_AstroMoon(t, lat, lon, &a, &b, &c, &d); printf("%.9f %.9f %.9f %.9f\n", a, b, c, d); }
        else if (kind[0] == 'e') { POV_AstroMoonEcl(t, &a, &b, &c); printf("%.9f %.9f %.6f\n", a, b, c); }
        else { POV_AstroSunEq(t, &a, &b, &c); printf("%.9f %.9f %.9f\n", a, b, c); }
    }
    return 0;
}
""")
    subprocess.run(["gcc", "-O2", "-Wall", "-Wextra", "-Werror", "-I", os.path.join(ROOT, "doomgeneric"), "-o", HARNESS, src,
                    os.path.join(ROOT, "doomgeneric", "pov_astro.c"), "-lm"], check=True)


def tearDownModule():
    pass            # WORK holds the harness that tests.test_shadow uses too; the temporary directory removes itself at exit


def c_run(rows):
    """rows: (kind, t, lat, lon); one output line each."""
    build_harness()
    text = "".join("%s %.9f %.9f %.9f\n" % row for row in rows)
    out = subprocess.run([HARNESS], input=text, capture_output=True, text=True, check=True).stdout.split("\n")
    return [[float(v) for v in line.split()] for line in out if line]


def unix(y, m, d, hh, mm, offset_hours=0):
    return calendar.timegm((y, m, d, hh, mm, 0)) - offset_hours * 3600


def angle_diff(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def noaa(unix_s, lat, lon):
    """NOAA's spreadsheet, column by column. Returns (azimuth from the north clockwise, elevation) in degrees, no refraction."""
    r = math.radians
    jd = unix_s / 86400.0 + 2440587.5
    jc = (jd - 2451545.0) / 36525.0
    l0 = (280.46646 + jc * (36000.76983 + jc * 0.0003032)) % 360
    m = 357.52911 + jc * (35999.05029 - 0.0001537 * jc)
    e = 0.016708634 - jc * (0.000042037 + 0.0000001267 * jc)
    ctr = (math.sin(r(m)) * (1.914602 - jc * (0.004817 + 0.000014 * jc)) + math.sin(r(2 * m)) * (0.019993 - 0.000101 * jc)
           + math.sin(r(3 * m)) * 0.000289)
    true_long = l0 + ctr
    app_long = true_long - 0.00569 - 0.00478 * math.sin(r(125.04 - 1934.136 * jc))
    obliq = 23 + (26 + (21.448 - jc * (46.815 + jc * (0.00059 - jc * 0.001813))) / 60) / 60
    corr = obliq + 0.00256 * math.cos(r(125.04 - 1934.136 * jc))
    decl = math.degrees(math.asin(math.sin(r(corr)) * math.sin(r(app_long))))
    y = math.tan(r(corr / 2)) ** 2
    eqt = 4 * math.degrees(y * math.sin(2 * r(l0)) - 2 * e * math.sin(r(m)) + 4 * e * y * math.sin(r(m)) * math.cos(2 * r(l0))
                           - 0.5 * y * y * math.sin(4 * r(l0)) - 1.25 * e * e * math.sin(2 * r(m)))
    minutes = (unix_s % 86400) / 60.0
    tst = (minutes + eqt + 4 * lon) % 1440
    ha = tst / 4 - 180 if tst / 4 >= 0 else tst / 4 + 180
    zen = math.degrees(math.acos(math.sin(r(lat)) * math.sin(r(decl)) + math.cos(r(lat)) * math.cos(r(decl)) * math.cos(r(ha))))
    cosa = (math.sin(r(lat)) * math.cos(r(zen)) - math.sin(r(decl))) / (math.cos(r(lat)) * math.sin(r(zen)))
    cosa = max(-1.0, min(1.0, cosa))
    az = (math.degrees(math.acos(cosa)) + 180) % 360 if ha > 0 else (540 - math.degrees(math.acos(cosa))) % 360
    return az, 90 - zen


def world_az(az_north):
    """The world's axes: 0 = east, counter-clockwise (north = 90). NOAA's azimuth runs from the north, clockwise."""
    return (90.0 - az_north) % 360.0


# (label, unix, place): 08:00, 12:00, 17:00 local time in Hamburg (CEST in June, CET in December); Sydney at noon (AEDT)
CASES = []
for _label, (_y, _m, _d), _off in (("21.06.", (2026, 6, 21), 2), ("21.12.", (2026, 12, 21), 1)):
    for _hour in (8, 12, 17):
        CASES.append(("Hamburg %s %02d:00" % (_label, _hour), unix(_y, _m, _d, _hour, 0, _off), HAMBURG))
CASES.append(("Sydney 21.12. 12:00", unix(2026, 12, 21, 12, 0, 11), SYDNEY))
CASES.append(("Sydney 21.06. 12:00", unix(2026, 6, 21, 12, 0, 10), SYDNEY))


class Sun(unittest.TestCase):
    def test_against_noaa_within_half_a_degree(self):
        got = c_run([("s", t, lat, lon) for _l, t, (lat, lon) in CASES])
        for (label, t, (lat, lon)), (az, el, _rise) in zip(CASES, got):
            ref_az, ref_el = noaa(t, lat, lon)
            self.assertLess(abs(el - ref_el), 0.5, (label, el, ref_el))
            self.assertLess(angle_diff(az, world_az(ref_az)), 0.5, (label, az, world_az(ref_az)))

    def test_what_the_programs_gets_is_in_fact_much_closer(self):
        # the same algorithm twice: only the arithmetic may differ (the bound says it; 0.5 degrees is the contract)
        times = [unix(2026, 1 + i % 12, 1 + (7 * i) % 28, (5 * i) % 24, (11 * i) % 60) for i in range(240)]
        for place in (HAMBURG, SYDNEY, (0.0, 0.0), (64.1, -21.9), (-54.8, -68.3)):
            got = c_run([("s", t, place[0], place[1]) for t in times])
            for t, (az, el, _r) in zip(times, got):
                ref_az, ref_el = noaa(t, *place)
                self.assertLess(abs(el - ref_el), 0.02, (t, place))
                if ref_el < 85:
                    self.assertLess(angle_diff(az, world_az(ref_az)), 0.05, (t, place, az, world_az(ref_az)))

    def test_plausible_in_hamburg_at_noon(self):
        # the sun stands highest at the solstice: 90 - latitude + declination (23.44 degrees); lowest at the other: minus
        got = c_run([("s", unix(2026, 6, 21, 11, 25), *HAMBURG), ("s", unix(2026, 12, 21, 11, 10), *HAMBURG)])
        (az_s, el_s, rising_s), (az_w, el_w, rising_w) = got
        self.assertLess(abs(el_s - (90 - HAMBURG[0] + 23.44)), 0.3)         # 59.9
        self.assertLess(abs(el_w - (90 - HAMBURG[0] - 23.44)), 0.3)         # 13.0
        self.assertLess(angle_diff(az_s, 270), 3.0)         # the south is 270 in the world's axes (0 east, counter-clockwise)
        self.assertLess(angle_diff(az_w, 270), 3.0)
        self.assertEqual((rising_s, rising_w), (0, 1))      # the noon of the day is a minute away either way

    def test_the_axes_of_the_world(self):
        # morning: east (0 degrees) side, afternoon: west (180); north is 90, south 270
        morning, evening = c_run([("s", unix(2026, 6, 21, 6, 0, 2), *HAMBURG), ("s", unix(2026, 6, 21, 20, 0, 2), *HAMBURG)])
        self.assertLess(angle_diff(morning[0], 45), 40)     # north-east in June: between east (0) and north (90)
        self.assertGreater(morning[0], 0)
        self.assertLess(angle_diff(evening[0], 135), 40)    # north-west: between north (90) and west (180)
        self.assertEqual((morning[2], evening[2]), (1, 0))
        # the southern hemisphere: the sun at noon stands in the NORTH (90)
        noon = c_run([("s", unix(2026, 6, 21, 1, 56), *SYDNEY)])[0]
        self.assertLess(angle_diff(noon[0], 90), 3.0)

    def test_published_example_25a(self):
        # Meeus 25.a: 1992 October 13, 0h TD (JD 2448908.5): right ascension 198.38083, declination -7.78507, R = 0.99766
        ra, dec, dist = c_run([("q", 2448908.5, 0, 0)])[0]
        self.assertLess(abs(ra - 198.38083), 0.0005)
        self.assertLess(abs(dec - -7.78507), 0.0005)
        self.assertLess(abs(dist - 0.99766), 0.00001)


def moon_vectors(unix_s, lat, lon):
    """The moon's azimuth (world axes) and elevation from vectors: the moon's geocentric vector from the published series
    (ecliptic longitude, latitude, distance), minus the observer's vector on the ellipsoid, rotated into the horizon."""
    jd = unix_s / 86400.0 + 2440587.5
    lam, bet, dist = c_run([("e", jd, 0, 0)])[0]
    t = (jd - 2451545.0) / 36525.0
    eps = math.radians(23.439291 - 0.0130042 * t + 0.00256 * math.cos(math.radians(125.04 - 1934.136 * t)))
    x = dist * math.cos(math.radians(bet)) * math.cos(math.radians(lam))
    y = dist * math.cos(math.radians(bet)) * math.sin(math.radians(lam))
    z = dist * math.sin(math.radians(bet))
    # ecliptic -> equatorial of date
    ye, ze = y * math.cos(eps) - z * math.sin(eps), y * math.sin(eps) + z * math.cos(eps)
    gmst = math.radians((280.46061837 + 360.98564736629 * (jd - 2451545.0)) % 360)
    lst = gmst + math.radians(lon)
    # the observer on the WGS84 ellipsoid (equatorial radius 6378.137 km, flattening 1/298.257), at sea level
    f = 1 / 298.257223563
    e2 = f * (2 - f)
    phi = math.radians(lat)
    n = 6378.137 / math.sqrt(1 - e2 * math.sin(phi) ** 2)
    ox, oy, oz = n * math.cos(phi) * math.cos(lst), n * math.cos(phi) * math.sin(lst), n * (1 - e2) * math.sin(phi)
    # the moon's vector rotated to the sidereal frame of the observer: equatorial x axis towards Greenwich's meridian of date
    mx, my, mz = x, ye, ze
    rx, ry, rz = mx - ox, my - oy, mz - oz
    # local frame: east, north, up
    east = (-math.sin(lst), math.cos(lst), 0.0)
    north = (-math.sin(phi) * math.cos(lst), -math.sin(phi) * math.sin(lst), math.cos(phi))
    up = (math.cos(phi) * math.cos(lst), math.cos(phi) * math.sin(lst), math.sin(phi))
    e_, n_, u_ = (sum(a * b for a, b in zip((rx, ry, rz), v)) for v in (east, north, up))
    el = math.degrees(math.atan2(u_, math.hypot(e_, n_)))
    az_north = math.degrees(math.atan2(e_, n_)) % 360
    return world_az(az_north), el


class Moon(unittest.TestCase):
    def test_published_example_47a(self):
        # Meeus 47.a: 1992 April 12, 0h TD (JD 2448724.5): apparent longitude 133.167265, latitude -3.229126, distance 368409.7 km
        lam, bet, dist = c_run([("e", 2448724.5, 0, 0)])[0]
        self.assertLess(abs(lam - 133.167265), 0.01)
        self.assertLess(abs(bet - -3.229126), 0.01)
        self.assertLess(abs(dist - 368409.7), 100.0)

    def test_position_against_the_vectors(self):
        times = [unix(2026, 1 + i % 12, 1 + (5 * i) % 28, (7 * i) % 24, (13 * i) % 60) for i in range(120)]
        for place in (HAMBURG, SYDNEY, (-1.3, 36.8)):
            got = c_run([("m", t, place[0], place[1]) for t in times])
            for t, (az, el, _lit, _ph) in zip(times, got):
                ref_az, ref_el = moon_vectors(t, *place)
                self.assertLess(abs(el - ref_el), 0.1, (t, place, el, ref_el))
                if el > -80 and ref_el < 85:
                    self.assertLess(angle_diff(az, ref_az), 0.1, (t, place, az, ref_az))

    def test_phase(self):
        # Meeus 49.a: the new moon of 1977 February 18 at JDE 2443192.65118 (3h 37m 42s TD, 47 s from UT)
        new = (2443192.65118 - 2440587.5) * 86400.0 - 47.0
        # a full moon with an eclipse: the total lunar eclipse of 1973 June 15 is greatest at about 11:50 UT
        full = unix(1973, 6, 15, 11, 50)
        first_quarter = unix(2026, 12, 17, 5, 0)       # within a day of the first quarter (17 December 2026, 05:43 UT)
        (_a, _e, lit_new, ph_new), (_a2, _e2, lit_full, ph_full), (_a3, _e3, lit_q, ph_q) = c_run(
            [("m", new, *HAMBURG), ("m", full, *HAMBURG), ("m", first_quarter, *HAMBURG)])
        self.assertLess(lit_new, 0.002)
        self.assertGreater(ph_new, 175)
        self.assertGreater(lit_full, 0.995)
        self.assertLess(ph_full, 10)
        self.assertLess(abs(lit_q - 0.5), 0.05)
        self.assertLess(abs(ph_q - 90), 6)

    def test_the_moon_follows_the_sun_through_the_month(self):
        # the lit share runs 0 -> 1 -> 0 in 29.5 days
        times = [unix(2026, 12, 1, 0, 0) + 86400 * d for d in range(0, 60)]
        lits = [row[2] for row in c_run([("m", t, *HAMBURG) for t in times])]
        self.assertLess(min(lits), 0.02)
        self.assertGreater(max(lits), 0.98)
        self.assertEqual(sum(1 for a, b, c in zip(lits, lits[1:], lits[2:]) if b > a and b > c and b > 0.9), 2)


# ---------------------------------------------------------------------------------------
# The lines and the sky that follows them
# ---------------------------------------------------------------------------------------
# The scene of the hashes below (taken with the program of before #1039, build 5fb3d03 of 2026-12-05): a wall, a tower, a block, three things
WORLD = ("cell 20 26 wall\ncell 21 26 wall\ncell 22 26 wall\ncell 23 26 wall\ncell 28 26 tower\n"
         "cell 25 24 cell\ncell 26 24 cell\ncell 25 25 cell\ncell 26 25 cell\n"
         "thing 1 monster 24.5 28.5 270\nthing 2 marauder 22.5 23.5 0\nthing 3 bird 29.5 23.5 0\n")
BASE_HASHES = {
    ("wueste", "672x324", 1000, 90): "3a295d05253e2e3279254c264990e75db0286abd2e2274dd2de0f7c451a002b0",
    ("wueste", "672x324", 1000, 135): "cf7ea094b070c684b32957fd0cc67208e417349cda539a540696963e91b0889e",
    ("gelbestadt", "672x324", 1130, 90): "c6b825a25ef43ae422333dfe9003a4598fd876df67b85589a365a58b8ac92331",
    ("gelbestadt", "672x324", 1130, 135): "829ba467c57a331b4c34c6a2d994348cd0ad0ce38909f5b1a048d7aa46d61d41",
    ("blaustadt", "672x324", 60, 90): "4fb700bdda6eb4e056ca04708049a9ed62f4e0d6fb12c2dbb36f0c5c1d040c13",
    ("blaustadt", "672x324", 60, 135): "087908af90710780b7cd9094118bb750f4ad9aeb3ec94ac851c492c1e77f50c7",
    (None, None, 600, 90): "9803073ec0613e7df6b53bf78d2df5adffb46ec7ad92b87a54415b89346a131b",
    (None, None, 600, 135): "942088f5e128a6c1029be2a7f2605f2e30aa8c8216c3e7e2d8b64617bd8a331c",
}


def scene(extra, angle, eye="24.5 20.5"):
    return WORLD + extra + "cam %s %s\nnext\nquit\n" % (eye, angle)


class Lines(unittest.TestCase):
    def test_valid_and_invalid_lines(self):
        good = ("clock 0\nclock 1782041100\nclock 4102444800\nplace 53.5511 9.9937\nplace -90 180\nplace 90 -180\nplace 0 0\n"
                "place 53 10\nnext\nquit\n")
        bad = ("clock -1\nclock 4102444801\nclock x\nclock\nclock 1 2\nclock 1.5\nclock 1e9\n"
               "place 90.1 0\nplace -90.1 0\nplace 0 180.1\nplace 0 -180.1\nplace x 0\nplace 0\nplace 1 2 3\nplace nan 0\n"
               "place inf 0\nnext\nquit\n")
        for theme in (None, "wueste"):
            rc, err, _ = ts.render(good, theme)
            self.assertEqual(rc, 0, err)
            self.assertIn("lines=10 rejected=0", err)
            rc, err, _ = ts.render(bad, theme)
            self.assertEqual(rc, 0, err)
            self.assertIn("lines=18 rejected=16", err)

    def test_without_a_clock_the_pictures_are_those_of_the_program_before(self):
        for (theme, size, minute, angle), digest in BASE_HASHES.items():
            frame = ts.render(scene("daytime %d\n" % minute, angle), theme, size, raw=True)[2][-1]
            self.assertEqual(hashlib.sha256(frame).hexdigest(), digest, (theme, minute, angle))

    def test_a_place_without_a_clock_changes_nothing(self):
        plain = ts.render(scene("daytime 1000\n", 90), "wueste", "672x324", raw=True)[2][-1]
        self.assertEqual(ts.render(scene("place -33.9 151.2\ndaytime 1000\n", 90), "wueste", "672x324", raw=True)[2][-1], plain)

    def test_a_clock_takes_over_from_daytime(self):
        t = unix(2026, 6, 21, 12, 0, 2)
        a = ts.render(scene("daytime 100\nclock %d\n" % t, 270), "wueste", "672x324", raw=True)[2][-1]
        b = ts.render(scene("clock %d\ndaytime 1100\n" % t, 270), "wueste", "672x324", raw=True)[2][-1]
        self.assertEqual(a, b)
        self.assertNotEqual(a, ts.render(scene("daytime 720\n", 270), "wueste", "672x324", raw=True)[2][-1])

    def test_default_place_is_hamburg(self):
        t = unix(2026, 12, 21, 11, 0)
        a = ts.render(scene("clock %d\n" % t, 270), "wueste", "672x324", raw=True)[2][-1]
        b = ts.render(scene("clock %d\nplace 53.5511 9.9937\n" % t, 270), "wueste", "672x324", raw=True)[2][-1]
        c = ts.render(scene("clock %d\nplace -33.8688 151.2093\n" % t, 270), "wueste", "672x324", raw=True)[2][-1]
        self.assertEqual(a, b)
        self.assertNotEqual(a, c)


class Palette(unittest.TestCase):
    def test_the_table_of_the_sun_s_height(self):
        for rising, anchors in ((1, theme_day.RISE_KEYS), (0, theme_day.SET_KEYS)):
            for el, minute in anchors:
                self.assertEqual(theme_day.minute_of_sun(el, rising), minute)
            self.assertEqual(theme_day.minute_of_sun(-90, rising), anchors[0][1])
            self.assertEqual(theme_day.minute_of_sun(90, rising), anchors[-1][1])
        # the way up runs through the keys night, dawn, morning, day, the way down through day, evening, sunset, dusk, night
        ups = [theme_day.minute_of_sun(e / 4.0, 1) for e in range(-80, 120)]
        downs = [theme_day.minute_of_sun(e / 4.0, 0) for e in range(-80, 120)]
        self.assertEqual(ups, sorted(ups))
        self.assertEqual(downs, sorted(downs, reverse=True))
        self.assertEqual({theme_day.KEYS[k][1] for k in range(len(theme_day.KEYS)) if theme_day.KEYS[k][0] in (360,)}, {"dawn"})
        self.assertEqual(dict(theme_day.KEYS)[theme_day.minute_of_sun(0, 0)], "sunset")

    def test_the_picture_draws_the_palette_of_the_sun_s_height(self):
        # the C table and the Python table agree: only the palette of the minute the sun's height chooses appears in the picture
        for name, theme in make_theme.THEMES.items():
            pals = theme_day.key_palettes(theme, make_theme.build_palette)
            for label, t in (("hamburg 21.12. 12:00", unix(2026, 12, 21, 12, 0, 1)), ("hamburg 21.06. 06:00", unix(2026, 6, 21, 6, 0, 2)),
                             ("hamburg 21.06. 21:50", unix(2026, 6, 21, 21, 50, 2)), ("hamburg 21.06. 12:00", unix(2026, 6, 21, 12, 0, 2)),
                             ("hamburg 21.12. 02:00", unix(2026, 12, 21, 2, 0, 1)), ("hamburg 21.12. 08:30", unix(2026, 12, 21, 8, 30, 1)),
                             ("hamburg 21.12. 16:20", unix(2026, 12, 21, 16, 20, 1))):
                az, el, rising = c_run([("s", t, *HAMBURG)])[0]
                minute = theme_day.minute_of_sun(el, int(rising))
                allowed = set(theme_day.palette_at(pals, minute))
                frame = ts.render(scene("shadows 0\nclock %d\n" % t, 270), name, "672x324")[2][-1]
                seen = set(ts.pixels(frame[2]))
                self.assertLessEqual(seen, allowed, (name, label, minute, sorted(seen - allowed)[:3]))
                other = set(theme_day.palette_at(pals, (minute + 500) % 1440))
                self.assertFalse(seen <= other, (name, label, minute))

    def test_a_winter_noon_is_not_a_summer_noon(self):
        # the same hour of the day, the sun 47 degrees higher: another key (morning-warm against day)
        w = ts.render(scene("clock %d\n" % unix(2026, 12, 21, 12, 0, 1), 270), "wueste", "672x324", raw=True)[2][-1]
        s = ts.render(scene("clock %d\n" % unix(2026, 6, 21, 12, 0, 2), 270), "wueste", "672x324", raw=True)[2][-1]
        self.assertNotEqual(w, s)


class Bodies(unittest.TestCase):
    """The discs in the picture stand where the astronomy puts them (the reference is the Python NOAA above and the vectors)."""

    SIZE = (672, 324)

    def find(self, name, t, place, colour_of, angle):
        w, h = self.SIZE
        frame = ts.render("clock %d\nplace %.4f %.4f\n" % (t, *place) + "cam 24.5 24.5 %.3f\nnext\nquit\n" % angle, name, "%dx%d" % self.SIZE)[2][-1]
        want = colour_of
        pts = [(i % w, i // w) for i, p in enumerate(ts.pixels(frame[2])) if p == want]
        return pts

    def screen(self, az, el, angle):
        w, h = self.SIZE
        f = w / 2.0
        delta = math.remainder(math.radians(az - angle), 2 * math.pi)
        return w / 2.0 - f * math.tan(delta), h / 2.0 - f * math.tan(math.radians(el)) / math.cos(delta)

    def test_the_sun_stands_where_noaa_puts_it(self):
        theme = make_theme.THEMES["wueste"]
        pals = theme_day.key_palettes(theme, make_theme.build_palette)
        # a time in Hamburg's summer evening and one in the winter noon: the sun between 12 and 22 degrees (over the border wall, under the top)
        cases = []
        for (y, m, d) in ((2026, 6, 21), (2026, 3, 20), (2026, 9, 10)):
            for minute in range(0, 1440, 5):
                t = unix(y, m, d, 0, 0) + minute * 60
                ref_az, ref_el = noaa(t, *HAMBURG)
                if 14.0 < ref_el < 20.0 and (ref_az > 180) == (len(cases) % 2 == 0):
                    cases.append((t, world_az(ref_az), ref_el))
                    break
        cases.append((unix(2026, 12, 21, 11, 10), world_az(noaa(unix(2026, 12, 21, 11, 10), *HAMBURG)[0]), noaa(unix(2026, 12, 21, 11, 10), *HAMBURG)[1]))
        self.assertGreaterEqual(len(cases), 3)
        for t, az, el in cases:
            for offset in (0.0, 30.0):
                angle = az + offset
                _a, _e, rising = c_run([("s", t, *HAMBURG)])[0]
                sun = pals[0][5]      # placeholder, replaced below
                minute = theme_day.minute_of_sun(el, int(rising))
                sun = theme_day.palette_at(pals, minute)[5]
                pts = self.find("wueste-open", t, HAMBURG, sun, angle)
                ex, ey = self.screen(az, el, angle)
                r = (self.SIZE[0] / 2.0) * math.tan(math.radians(4.5))
                self.assertGreater(len(pts), 0.4 * math.pi * r * r * (0.5 if el < 13 else 1.0), (t, offset, len(pts)))
                visible = [p for p in pts if p[1] < 162 + 0]
                cx = sum(p[0] for p in pts) / len(pts) + 0.5
                self.assertLess(abs(cx - ex), 2.0, (t, offset, cx, ex))
                # the vertical centre is trusted only when the wall (8.7 degrees) does not cut the disc
                if el - 4.5 > 9.5:
                    cy = sum(p[1] for p in pts) / len(pts) + 0.5
                    self.assertLess(abs(cy - ey), 2.0, (t, offset, cy, ey))

    def test_the_moon_is_lit_towards_the_sun_in_the_phase_it_has(self):
        theme = make_theme.THEMES["wueste"]
        pals = theme_day.key_palettes(theme, make_theme.build_palette)
        w, h = self.SIZE
        # four moons in the picture (between 12 and 22 degrees, the sun under the horizon): a thin crescent, a half, a gibbous and a full one
        wanted = {"crescent": (0.08, 0.30), "half": (0.42, 0.58), "gibbous": (0.75, 0.95), "full": (0.985, 1.0)}
        picked = {}
        start = unix(2026, 3, 1, 0, 0)
        for step in range(0, 160 * 8):
            t = start + step * 10800
            az, el, lit, phase = c_run([("m", t, *HAMBURG)])[0]
            sun_el = c_run([("s", t, *HAMBURG)])[0][1]
            if 12.0 < el < 22.0 and sun_el < -4.0:
                for name, (lo, hi) in wanted.items():
                    if lo <= lit <= hi and name not in picked:
                        picked[name] = t
        self.assertEqual(sorted(picked), sorted(wanted), picked)
        found = 0
        for t in picked.values():
            az, el, lit, phase = c_run([("m", t, *HAMBURG)])[0]
            found += 1
            _sa, _se, rising = c_run([("s", t, *HAMBURG)])[0]
            sun_az, sun_el, _r = c_run([("s", t, *HAMBURG)])[0]
            minute = theme_day.minute_of_sun(sun_el, int(_r))
            moon_colour = theme_day.palette_at(pals, minute)[35]
            pts = self.find("wueste-open", t, HAMBURG, moon_colour, az)
            r = (w / 2.0) * math.tan(math.radians(3.6))
            share = len(pts) / (math.pi * r * r)
            self.assertLess(abs(share - lit), 0.08, (t, share, lit))
            # the lit part leans towards the sun: its centroid, seen from the disc's centre, points the way of the position angle
            ex, ey = self.screen(az, el, az)
            cx = sum(p[0] for p in pts) / len(pts) + 0.5 - ex
            cy = -(sum(p[1] for p in pts) / len(pts) + 0.5 - ey)
            if lit < 0.9 and lit > 0.02:
                dth = math.radians(sun_az - az)
                es, em = math.radians(sun_el), math.radians(el)
                right, up = -math.sin(dth) * math.cos(es), math.cos(em) * math.sin(es) - math.sin(em) * math.cos(es) * math.cos(dth)
                want = math.degrees(math.atan2(up, right))
                got = math.degrees(math.atan2(cy, cx))
                self.assertLess(angle_diff(got, want), 12.0, (t, got, want))
        self.assertEqual(found, 4)


if __name__ == "__main__":
    unittest.main()
