#!/usr/bin/env python3
"""Query the 392-town table for the total solar eclipse of 2 August 2027.

Standard library only. Reads ../data/eclipse_2027_392_towns.csv by default.

Examples
    python3 scripts/lookup_town.py luxor
    python3 scripts/lookup_town.py --country Spain --type total
    python3 scripts/lookup_town.py --min-totality 240 --max-cloud 25
    python3 scripts/lookup_town.py --min-totality 240 --max-cloud 25 --sort cloud --format csv
    python3 scripts/lookup_town.py --list-countries
"""
import argparse
import csv
import json
import os
import sys
import unicodedata
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CSV = os.path.join(HERE, "..", "data", "eclipse_2027_392_towns.csv")

SORTS = {
    "name": lambda r: fold(r["name"]),
    "totality": lambda r: -r["totality_seconds"],
    "cloud": lambda r: (r["aug_cloud_cover_pct"] is None, r["aug_cloud_cover_pct"] or 0),
    "altitude": lambda r: -(r["sun_alt_max_deg"] if r["sun_alt_max_deg"] is not None else -99),
    "obscuration": lambda r: -r["obscuration_pct"],
    "edge": lambda r: r["path_edge_distance_km"],
}

INT_COLS = ("elevation_m", "totality_seconds", "aug_cloud_cover_pct")
FLOAT_COLS = ("lat", "lon", "magnitude", "obscuration_pct", "sun_alt_max_deg", "sun_azimuth_max_deg",
              "c1_sun_alt_deg", "c2_sun_alt_deg", "c3_sun_alt_deg", "c4_sun_alt_deg",
              "distance_to_centre_line_km", "path_edge_distance_km", "aug_mean_high_c")
BOOL_COLS = ("inside_path", "near_path_edge")


def fold(s):
    """Lower-case and strip accents so that 'Malaga' finds 'Málaga'."""
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def load(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            for c in INT_COLS:
                r[c] = int(r[c]) if r[c] != "" else None
            for c in FLOAT_COLS:
                r[c] = float(r[c]) if r[c] != "" else None
            for c in BOOL_COLS:
                r[c] = r[c] == "true"
            rows.append(r)
    return rows


def fmt_row(r):
    if r["eclipse_type"] == "total":
        main = f"{r['totality_formatted']:>6}  {r['c2_local']}-{r['c3_local']}"
    else:
        main = f"{r['obscuration_pct']:5.1f}%  partial, max {r['max_local']}"
    cloud = "n/a" if r["aug_cloud_cover_pct"] is None else f"{r['aug_cloud_cover_pct']}%"
    alt = "n/a" if r["sun_alt_max_deg"] is None else f"{r['sun_alt_max_deg']:.1f}"
    return (f"{r['name']:<26} {r['country']:<16} {r['eclipse_type']:<7} {main:<34} "
            f"Sun {alt:>5} deg {r['sun_compass_max']:<3} cloud {cloud:>4}")


def detail(r):
    cs = "n/a" if r["aug_cloud_cover_pct"] is None else f"{r['aug_cloud_cover_pct']}%"
    lines = [
        f"{r['name']}, {r['country']}  ({r['lat']:.3f}, {r['lon']:.3f}, {r['elevation_m']} m)  {r['timezone']}  {r['tz_label']}",
        f"  URL            {r['url']}",
        f"  Type           {r['eclipse_type']}   magnitude {r['magnitude']:.4f}   obscuration {r['obscuration_pct']:.1f}%",
        f"  C1  (local)    {r['c1_local'] or '-':<9} UTC {r['c1_utc'] or '-'}",
    ]
    if r["eclipse_type"] == "total":
        lines += [
            f"  C2  (local)    {r['c2_local']:<9} UTC {r['c2_utc']}",
            f"  Max (local)    {r['max_local']:<9} UTC {r['max_utc']}",
            f"  C3  (local)    {r['c3_local']:<9} UTC {r['c3_utc']}",
        ]
    else:
        lines.append(f"  Max (local)    {r['max_local']:<9} UTC {r['max_utc']}")
    lines += [
        f"  C4  (local)    {r['c4_local'] or '-':<9} UTC {r['c4_utc'] or '-'}",
    ]
    if r["eclipse_type"] == "total":
        lines.append(f"  Totality       {r['totality_formatted']} ({r['totality_seconds']} s)")
    alt = "n/a (horizon)" if r["sun_alt_max_deg"] is None else f"{r['sun_alt_max_deg']:.1f} deg"
    lines.append(f"  Sun at max     {alt}, azimuth {r['sun_azimuth_max_deg']:.1f} deg ({r['sun_compass_max']})")
    if r["inside_path"]:
        lines.append(f"  Path           {r['distance_to_centre_line_km']:g} km from the centre line, "
                     f"{r['path_edge_distance_km']:g} km inside the {r['path_edge_side']} edge")
    else:
        lines.append(f"  Path           {r['path_edge_distance_km']:g} km outside the path of totality "
                     f"({r['distance_to_centre_line_km']:g} km to the centre line)")
    lines.append(f"  August cloud   {cs} mean cover (NASA POWER 2001-2020), mean high {r['aug_mean_high_c']} C")
    if r["horizon_note"]:
        lines.append(f"  Note           {r['horizon_note']}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("query", nargs="?", help="slug or part of a town name (accents ignored)")
    ap.add_argument("--csv", default=DEFAULT_CSV, help="path to eclipse_2027_392_towns.csv")
    ap.add_argument("--country", help="country name, case and accents ignored (substring)")
    ap.add_argument("--type", choices=("total", "partial"), help="eclipse type at the town")
    ap.add_argument("--min-totality", type=int, metavar="SECONDS", help="minimum totality in seconds (240 = 4 min)")
    ap.add_argument("--max-cloud", type=int, metavar="PCT", help="maximum August mean cloud cover, percent")
    ap.add_argument("--min-sun-alt", type=float, metavar="DEG", help="minimum Sun altitude at maximum")
    ap.add_argument("--sort", choices=sorted(SORTS), default=None, help="default: totality when filtering, else name")
    ap.add_argument("--limit", type=int, help="show at most this many rows")
    ap.add_argument("--format", choices=("table", "csv", "json", "detail"), default=None,
                    help="default: detail for one match, table otherwise")
    ap.add_argument("--list-countries", action="store_true", help="list countries with town counts and exit")
    a = ap.parse_args(argv)

    rows = load(a.csv)
    if a.list_countries:
        for c, n in sorted(Counter(r["country"] for r in rows).items()):
            print(f"{c:<28} {n}")
        return 0

    sel = rows
    if a.query:
        q = fold(a.query)
        exact = [r for r in rows if r["slug"] == q or fold(r["name"]) == q]
        sel = exact or [r for r in rows if q in r["slug"] or q in fold(r["name"])]
    if a.country:
        c = fold(a.country)
        sel = [r for r in sel if c in fold(r["country"])]
    if a.type:
        sel = [r for r in sel if r["eclipse_type"] == a.type]
    if a.min_totality is not None:
        sel = [r for r in sel if r["totality_seconds"] >= a.min_totality]
    if a.max_cloud is not None:
        sel = [r for r in sel if r["aug_cloud_cover_pct"] is not None and r["aug_cloud_cover_pct"] <= a.max_cloud]
    if a.min_sun_alt is not None:
        sel = [r for r in sel if r["sun_alt_max_deg"] is not None and r["sun_alt_max_deg"] >= a.min_sun_alt]

    filtering = any(v is not None for v in (a.min_totality, a.max_cloud, a.min_sun_alt, a.type))
    key = a.sort or ("totality" if filtering else "name")
    sel.sort(key=SORTS[key])
    if a.limit:
        sel = sel[:a.limit]

    if not sel:
        print("No towns match.", file=sys.stderr)
        return 1

    fmt = a.format or ("detail" if len(sel) == 1 else "table")
    if fmt == "json":
        json.dump(sel, sys.stdout, ensure_ascii=False, indent=1)
        print()
    elif fmt == "csv":
        w = csv.DictWriter(sys.stdout, fieldnames=list(sel[0].keys()), lineterminator="\n")
        w.writeheader()
        for r in sel:
            w.writerow({k: ("" if v is None else v) for k, v in r.items()})
    elif fmt == "detail":
        print("\n\n".join(detail(r) for r in sel))
    else:
        for r in sel:
            print(fmt_row(r))
        print(f"\n{len(sel)} town(s)", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
