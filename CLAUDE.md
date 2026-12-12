# Nyíregyháza public transport: optimisation study

Owner: Csontos Dávid (Optifind, https://optifindlabs.com). The owner writes in Hungarian; answer in Hungarian.
Code, comments, commit messages and file names are in English.

## Goal

Show, with public data only, how the Nyíregyháza local bus network could serve people better
**with the same resources**. No new buses, no extra vehicle-km, no extra driver hours.
This is a portfolio and LinkedIn project for Optifind, and possibly a conversation starter
with the city or the operator later. It is not commissioned by anyone.

## Phases (stop and report to the owner at the end of each phase)

1. **Diagnosis.** Measure the current network from the GTFS:
   - frequency by line, stop and time of day;
   - coverage (population within walking distance of a stop with useful service);
   - travel time / accessibility to key destinations (centre, hospital, railway station, industrial parks, schools);
   - clockface regularity, parallel/overlapping lines, transfer timing with trains at the railway station;
   - resource baseline (estimated peak vehicles, vehicle-km, vehicle-hours).
2. **Low-risk improvements at equal resources.** Timetable-level changes that need no demand data:
   - clockface timetables;
   - coordinated headways on shared corridors;
   - better train connections;
   - removal of redundant overlap.
   Quantify each change against the phase 1 metrics.
3. **Resource reallocation / network redesign** (only if the owner says go after phase 2).
   It depends on estimated demand, so present it as scenarios with explicit assumptions.

## Non-negotiable rules

- **Never invent numbers.** Every figure in a chart, a table or a text must come from a script in this repo run on a dataset listed in `docs/sources.md`. If something is estimated, say so and state the assumption.
- **Demand is not known.** There is no public ridership data. Population and destinations are proxies. Never present a demand-based result as fact.
- **Equal resources means measured equality.** Compute the baseline from the GTFS and show that every proposal stays at or under it (peak vehicles, vehicle-km, vehicle-hours). The GTFS has no `block_id`, so peak vehicles must be estimated by chaining trips with a stated minimum layover. Document the method.
- **Respect the operating constraints we cannot see.** Driver shifts, depot location, school runs and contracts are not in the data. Name them as limitations; do not claim a proposal is ready to run.
- **Constructive tone.** Public-facing text never mocks the city, the operator or the planners. Frame it as "what more could the same buses do?". The network was reworked in September 2025 and December 2026, so do not call it outdated unless the data shows it.
- **Public text style** (README findings, chart titles, LinkedIn drafts): plain, specific, no buzzwords, no exclamation marks, no em or en dashes, no exaggeration. Hungarian first.
- **Privacy and licences.** Use official open data first (GTFS, KSH, OpenStreetMap). No personal data. Check the terms before scraping any website. Credit OpenStreetMap ("© OpenStreetMap contributors", ODbL) and KSH on every map or chart that uses them.
- Never name the owner's employers or clients. Never show a phone number.

## Data (details and status in docs/sources.md)

- `data/raw/` is immutable and gitignored. Re-download with `uv run python scripts/download_data.py`.
- `data/interim/` holds derived working files (gitignored). `data/processed/` holds small, final, committed tables.
- GTFS: national Volánbusz/MÁV bus feed (KTI, CC0). The Nyíregyháza local network is `agency_id = hkir_V-17206`. IDs are prefixed (`hkir_`). Valid 2026-12-12 to 2027-03-12, so it already includes the 2026-12-13 timetable change.
- Checked on 2026-12-12: 69 route variants, 502 stop IDs, 4016 trips; 1236 trips on a weekday (2026-12-15), 775 on Saturday, 724 on Sunday. Every trip has a shape. `trips.txt` has a `trip_realtime_id` column, which hints at a realtime feed (not checked yet).
- The file is large (about 120 MB zipped, 650 MB unzipped; `shapes.txt` is 430 MB). Filter to the Nyíregyháza agency once and save the subset to `data/interim/` (for example as Parquet), then work from the subset.

## Stack

- Python managed with **uv**. Pin Python 3.12 (`uv python pin 3.12`), because 3.14 is installed but geo wheels may lag.
- Suggested libraries:
  - data: pandas or polars, pyarrow;
  - geo: geopandas, shapely, pyproj, osmnx;
  - GTFS: gtfs-kit or partridge;
  - maps: folium or pydeck, plus matplotlib;
  - optimisation: OR-Tools or PuLP.
- **r5py needs Java 21, which is not installed.** Ask the owner before installing a JDK, or use a pure-Python routing approach (for example a RAPTOR-style scan on the GTFS plus walking from OSM).
- Use EOV (EPSG:23700) for distances and areas, and WGS84 (EPSG:4326) for web maps.
- Put reusable code in `src/nyiregy/`, runnable steps in `scripts/`, and exploration in `notebooks/`. Final maps and figures go in `outputs/`.

## Environment notes

- Windows; the path contains "á" (`C:\Users\Dávid\...`). Use `pathlib` and UTF-8 everywhere (`encoding="utf-8-sig"` for GTFS text files).
- Git Bash and PowerShell are both available.

## Git

- Remote: https://github.com/Puffi156/nyiregy-kozelekedes.git (branch `main`).
- Commit locally in small, descriptive steps. **Push only when the owner explicitly says "push".**
- Never commit raw data, large outputs, `.env` or `.claude/`.
