# de440s-eclipse-2027

Local circumstances of the total solar eclipse of 2 August 2027 for 392 towns in 103 countries, computed from NASA JPL DE440s, with a lookup tool and an independent Skyfield cross-check.

| | |
|---|---|
| Towns | 392 (259 inside the path of totality, 133 partial only) |
| Per town | C1, C2, maximum, C3, C4 in local clock and UTC; totality in seconds; magnitude and obscuration; Sun altitude and azimuth; distance to the path edge; August mean cloud cover (NASA POWER, 2001-2020) |
| Ephemeris | NASA JPL DE440s, delta T = 69.1 s |
| Lunar limb | Smooth, no atmospheric refraction |
| Radii | Sun 959.63 arcsec at 1 AU; Moon k1 = 0.272488, k2 = 0.272281 (NASA convention) |
| Data licence | CC BY 4.0 (`LICENSE-DATA`) |
| Code licence | MIT (`LICENSE-CODE`) |

## Files

```
data/eclipse_2027_392_towns.csv    one row per town, 39 columns
data/eclipse_2027_392_towns.json   the same rows with a metadata block
scripts/lookup_town.py             query and filter the table (standard library only)
scripts/verify_de440s_sample.py    cross-check any town against Skyfield and de440s.bsp
tests/test_dataset.py              counts, anchor values, consistency of C2 to C3 with totality
verification/                      output of the full Skyfield cross-check
CITATION.cff
```

## Look up a town

```
python3 scripts/lookup_town.py luxor
```

```
Luxor, Egypt  (25.700, 32.639, 76 m)  Africa/Cairo  EEST (UTC+3)
  URL            https://pithandplate.com/2027-solar-eclipse/luxor/
  Type           total   magnitude 1.0354   obscuration 100.0%
  C1  (local)    11:40:17  UTC 08:40:17
  C2  (local)    13:02:07  UTC 10:02:07
  Max (local)    13:05:17  UTC 10:05:17
  C3  (local)    13:08:27  UTC 10:08:27
  C4  (local)    14:26:33  UTC 11:26:33
  Totality       6m 20s (380 s)
  Sun at max     81.8 deg, azimuth 196.0 deg (SSW)
  Path           13.6 km from the centre line, 115 km inside the southern edge
  August cloud   9% mean cover (NASA POWER 2001-2020), mean high 40.9 C
```

Filter by totality (seconds) and August cloud cover (percent). 67 towns have at least 4 minutes of totality and a mean August cloud cover of 25% or less:

```
python3 scripts/lookup_town.py --min-totality 240 --max-cloud 25
python3 scripts/lookup_town.py --country Spain --type total --min-totality 240 --max-cloud 20
python3 scripts/lookup_town.py --min-totality 240 --max-cloud 25 --sort cloud --format csv > shortlist.csv
python3 scripts/lookup_town.py --list-countries
```

```
Tarifa                     Spain            total   4m 38s  10:45:10-10:49:48          Sun  38.2 deg E   cloud  20%
Algeciras                  Spain            total   4m 28s  10:45:28-10:49:56          Sun  38.3 deg E   cloud  20%
La Línea de la Concepción  Spain            total   4m 23s  10:45:38-10:50:01          Sun  38.4 deg E   cloud  20%
```

Names ignore accents (`malaga` finds Málaga). Options: `--country`, `--type total|partial`, `--min-sun-alt`, `--sort name|totality|cloud|altitude|obscuration|edge`, `--limit`, `--format table|csv|json|detail`.

## Check a town against DE440s

Needs `pip install skyfield numpy` and `de440s.bsp` (about 32 MB) from NAIF: <https://naif.jpl.nasa.gov/pub/naif/generic_kernels/spk/planets/de440s.bsp>.

```
python3 scripts/verify_de440s_sample.py --bsp de440s.bsp luxor girga tarifa malaga seville aswan
```

```
town                  type          C1      C2      C3      C4     Max   (seconds, published minus Skyfield)
luxor                 total      +0.24   +0.49   -0.41   -0.28   -0.16
girga                 total      -0.45   -0.41   -0.41   -0.36   -0.07
tarifa                total      +0.16   +0.43   -0.16   -0.14   -0.40
malaga                total      +0.01   +0.50   -0.02   -0.41   +0.01
seville               partial    +0.07       -       -   +0.19   -0.37
aswan                 partial    +0.05       -       -   -0.35   -0.41
```

The script asks Skyfield for the topocentric Sun-Moon separation at each published contact time. At C1 and C4 the separation should equal the sum of the apparent radii (Sun plus Moon at k1), and at C2 and C3 the difference (Moon at k2 minus Sun). The angular residual is converted to seconds of time with the local rate of change of the separation. The maximum is compared with the time of minimum separation, except where the maximum is at sunrise or sunset (the true minimum is below the horizon).

Full run over all 392 towns (`--all`): 1,685 timings compared, worst residual 0.55 s, none outside the 3 s tolerance. The residuals are consistent with the whole-second rounding of the published clocks. The complete output is in `verification/skyfield-crosscheck-all-392.txt`.

## Method and limits

- Contact times come from Besselian elements fitted to DE440s, evaluated for each town's latitude, longitude and elevation (WGS 84), with the zone offset taken from the IANA time zone.
- The lunar limb is smooth. The real limb has mountains and valleys that change the contact times, and the effect on totality is a few seconds in the middle of the path and larger near the edges. Published tables built on lunar limb profiles can differ from these figures by 1 to 2 s in the middle of the path.
- 38 towns are flagged `near_path_edge` (within about 10 km of a limit). Their totality is short, changes quickly with position, and is the most sensitive to the limb profile. Treat those durations as estimates. Examples: Málaga is 8.9 km inside the northern edge (1m 51s) and Ronda 4.5 km inside (1m 20s).
- Cloud cover is a 20-year August mean of a satellite reanalysis for the town's grid cell. It is climatology, not a forecast.
- Sun altitudes are geometric (no refraction). Where the maximum falls at sunrise or sunset (`horizon_note`), the altitude column is empty.
- Where C1 or C4 is below the horizon, the clock columns are empty and `horizon_note` says when the Sun rises or sets.

## Columns

`slug`, `name`, `country`, `lat`, `lon` (decimal degrees, east and north positive), `elevation_m`, `timezone` (IANA), `tz_label` (as printed on the town page), `eclipse_type` (`total` or `partial`), `c1_local`, `c1_utc`, `c2_local`, `c2_utc`, `max_local`, `max_utc`, `c3_local`, `c3_utc`, `c4_local`, `c4_utc` (all `HH:MM:SS` on 2027-08-02), `totality_seconds` (C3 minus C2; 0 for partial), `totality_formatted`, `horizon_note`, `magnitude`, `obscuration_pct`, `sun_alt_max_deg`, `sun_azimuth_max_deg`, `sun_compass_max`, `c1_sun_alt_deg`, `c2_sun_alt_deg`, `c3_sun_alt_deg`, `c4_sun_alt_deg`, `inside_path`, `near_path_edge`, `distance_to_centre_line_km`, `path_edge_distance_km` (inside the path: to the nearest limit; outside: to the path of totality), `path_edge_side` (`northern` or `southern` limit, inside the path only), `aug_cloud_cover_pct`, `aug_mean_high_c`, `url`.

## Tests

```
python3 -m unittest discover -s tests -v
```

## Related resources

- Interactive 3D shadow viewer: <https://pithandplate.com/2027-eclipse-path/>
- 392-town lookup: <https://pithandplate.com/2027-solar-eclipse/cities/>
- Free embeddable eclipse and Moon widgets: <https://pithandplate.com/widgets/>
- Zenodo record, regional path maps and a 23-place local-circumstance dataset (v1.0.1): <https://doi.org/10.5281/zenodo.25253288>

## Citation

See `CITATION.cff`. The Zenodo record above archives the 23-place field-kit dataset and vector maps. This repository extends the same method to 392 towns, and it is cited separately.

## Licences

Code in `scripts/` and `tests/`: MIT, see `LICENSE-CODE`. Data in `data/`: CC BY 4.0, see `LICENSE-DATA`.
