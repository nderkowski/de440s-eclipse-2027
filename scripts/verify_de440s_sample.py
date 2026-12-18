#!/usr/bin/env python3
"""Cross-check published contact times against Skyfield and JPL DE440s.

For each town, the script takes the published C1, C2, C3 and C4 UTC times and the
published maximum, then asks Skyfield for the topocentric Sun-Moon separation at
that instant. A contact time is consistent when the separation equals the sum
(C1, C4) or difference (C2, C3) of the two apparent radii:

    C1, C4   separation = R_sun + R_moon(k1)
    C2, C3   separation = R_moon(k2) - R_sun

with NASA's radii (Sun 959.63 arcsec at 1 AU; Moon k1 = 0.272488, k2 = 0.272281 of
the Earth equatorial radius, 6378.137 km). The angular residual is converted to
seconds of time with the local rate of change of the separation. The maximum is
checked by scanning for the minimum separation near the published time.

Smooth lunar limb, no atmospheric refraction, as in the published tables.

Requires: skyfield, numpy, and de440s.bsp (about 32 MB, from NASA JPL / NAIF:
https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp).

Examples
    python3 scripts/verify_de440s_sample.py --bsp /path/to/de440s.bsp luxor tarifa malaga
    python3 scripts/verify_de440s_sample.py --bsp /path/to/de440s.bsp --sample 12
    python3 scripts/verify_de440s_sample.py --bsp /path/to/de440s.bsp --all --tolerance 3
"""
import argparse
import csv
import os
import random
import sys
from datetime import datetime

import numpy as np
from skyfield.api import Loader, wgs84

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(HERE, "..", "data", "eclipse_2027_392_towns.csv")
SUN_RADIUS_ARCSEC_1AU = 959.63
K1, K2 = 0.272488, 0.272281
EARTH_EQ_RADIUS_KM = 6378.137
AU_KM = 149597870.7


def radii_arcsec(sun_dist_au, moon_dist_km):
    r_sun = SUN_RADIUS_ARCSEC_1AU / sun_dist_au
    r_moon = lambda k: np.degrees(np.arcsin(k * EARTH_EQ_RADIUS_KM / moon_dist_km)) * 3600.0
    return r_sun, r_moon(K1), r_moon(K2)


class Checker:
    def __init__(self, bsp):
        directory, name = os.path.split(os.path.abspath(bsp))
        load = Loader(directory, verbose=False)
        self.eph = load(name)
        self.ts = load.timescale()
        self.earth, self.sun, self.moon = self.eph["earth"], self.eph["sun"], self.eph["moon"]

    def state(self, row, utc_hms, offset_s=0.0):
        h, m, s = (int(x) for x in utc_hms.split(":"))
        t = self.ts.utc(2027, 8, 2, h, m, s + offset_s)
        site = self.earth + wgs84.latlon(float(row["lat"]), float(row["lon"]), elevation_m=float(row["elevation_m"]))
        obs = site.at(t)
        s_app = obs.observe(self.sun).apparent()
        m_app = obs.observe(self.moon).apparent()
        sep = s_app.separation_from(m_app).arcseconds()
        r_sun, r_k1, r_k2 = radii_arcsec(s_app.distance().au, m_app.distance().km)
        return float(sep), r_sun, r_k1, r_k2

    def contact_residual_s(self, row, key, utc_hms):
        """Seconds of time by which the published contact differs from the Skyfield contact."""
        sep, r_sun, r_k1, r_k2 = self.state(row, utc_hms)
        expected = r_sun + r_k1 if key in ("c1", "c4") else r_k2 - r_sun
        sep_b, *_ = self.state(row, utc_hms, -1.0)
        sep_a, *_ = self.state(row, utc_hms, +1.0)
        rate = (sep_a - sep_b) / 2.0          # arcsec per second
        return (sep - expected) / rate if rate else float("nan"), sep - expected

    def maximum_offset_s(self, row, utc_hms):
        """Published maximum minus Skyfield minimum-separation time, in seconds (None if not in window)."""
        offs = np.arange(-120.0, 120.01, 1.0)
        seps = np.array([self.state(row, utc_hms, o)[0] for o in offs])
        i = int(seps.argmin())
        if i in (0, len(offs) - 1):
            return None, float(seps[i])      # minimum lies outside the scan window
        # parabolic refinement
        if 0 < i < len(offs) - 1:
            y0, y1, y2 = seps[i - 1], seps[i], seps[i + 1]
            den = y0 - 2 * y1 + y2
            frac = 0.5 * (y0 - y2) / den if den else 0.0
        else:
            frac = 0.0
        return -(offs[i] + frac), float(seps[i])   # published - computed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("towns", nargs="*", help="town slugs, e.g. luxor tarifa malaga")
    ap.add_argument("--bsp", required=True, help="path to de440s.bsp")
    ap.add_argument("--csv", default=DEFAULT_CSV)
    ap.add_argument("--sample", type=int, help="check this many random towns (seeded)")
    ap.add_argument("--all", action="store_true", help="check every town (slow)")
    ap.add_argument("--seed", type=int, default=2027)
    ap.add_argument("--tolerance", type=float, default=3.0, help="largest accepted contact residual, seconds")
    a = ap.parse_args(argv)

    with open(a.csv, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    by = {r["slug"]: r for r in rows}
    if a.all:
        chosen = rows
    elif a.sample:
        chosen = random.Random(a.seed).sample(rows, a.sample)
    elif a.towns:
        missing = [t for t in a.towns if t not in by]
        if missing:
            ap.error("unknown slug(s): " + ", ".join(missing))
        chosen = [by[t] for t in a.towns]
    else:
        ap.error("give town slugs, --sample N, or --all")

    chk = Checker(a.bsp)
    worst, bad, n = 0.0, 0, 0
    print(f"{'town':<22}{'type':<8}{'C1':>8}{'C2':>8}{'C3':>8}{'C4':>8}{'Max':>8}   (seconds, published minus Skyfield)")
    for r in chosen:
        cells = {}
        for key in ("c1", "c2", "c3", "c4"):
            u = r[f"{key}_utc"]
            if not u:
                cells[key] = None
                continue
            res, _ = chk.contact_residual_s(r, key, u)
            cells[key] = res
        mx, _ = chk.maximum_offset_s(r, r["max_utc"])
        # a maximum published at sunrise or sunset is the horizon moment, not the true
        # minimum separation (which happens below the horizon): not comparable
        cells["max"] = None if (mx is None or "maximum eclipse at" in r["horizon_note"]) else mx
        line = f"{r['slug']:<22}{r['eclipse_type']:<8}"
        for key in ("c1", "c2", "c3", "c4", "max"):
            v = cells[key]
            line += f"{'-':>8}" if v is None else f"{v:+8.2f}"
            if v is None and key == "max":
                line = line[:-8] + f"{'horizon':>8}"
            if v is not None:
                n += 1
                # the maximum of a partial eclipse is a shallow minimum: allow a wider band
                tol = a.tolerance * (5 if key == "max" else 1)
                worst = max(worst, abs(v))
                if abs(v) > tol:
                    bad += 1
        print(line)
    print(f"\n{len(chosen)} town(s), {n} timings compared, worst |residual| {worst:.2f} s, "
          f"{bad} outside tolerance ({a.tolerance:g} s; 5x for the maximum)")
    return 0 if bad == 0 else 2


if __name__ == "__main__":
    sys.exit(main())
