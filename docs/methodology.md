# Methodology

Status: phase 1, first part (timetable description and resource baseline). Last run on 2026-12-12.

All figures come from the scripts below, run on the KTI public GTFS listed in `docs/sources.md`.

## Pipeline

| Step | Command | Output |
|---|---|---|
| Filter the national feed | `uv run python scripts/filter_gtfs.py` | `data/interim/gtfs_nyiregyhaza/*.parquet` |
| Check the subset | `uv run python scripts/validate_subset.py` | `data/processed/validation_summary.csv` |
| Describe one day | `uv run python scripts/describe_network.py --date 2026-12-15` | `data/processed/*_20261215.csv` |
| Maps | `uv run python scripts/build_maps.py --date 2026-12-15` | `outputs/maps/*_20261215.html` |

## 1. Filtering

The zip is read without extracting it. `routes.txt` is filtered to `agency_id = hkir_V-17206`,
then `trips`, `stop_times` (streamed in chunks of 500 000 rows), `stops` (used stops plus their
parent stations), `calendar`, `calendar_dates` and `shapes` (streamed) are filtered by key.
The subset matches every count recorded in CLAUDE.md (69 route variants, 502 stop IDs,
4016 trips, 1236 / 775 / 724 trips on the reference weekday, Saturday and Sunday).

## 2. Reference day

2026-12-15 is a **Tuesday**. Tuesday, Wednesday and Thursday of that week have the same number
of trips and the same revenue vehicle-km, so the choice of day within the week does not change
the results. Service on a day follows the GTFS rules: `calendar` weekday flag within the date
range, plus `calendar_dates` additions, minus `calendar_dates` removals.

## 3. Definitions

- **Route variant:** a row of `routes.txt` (for example 10, 10A, 10J, 10Y).
- **Line number:** variants merged by removing one trailing letter (10A, 10J, 10Y → 10;
  H30 stays H30). This is an assumption based on the naming pattern, not an official grouping.
- **Trip start / end:** departure at the first stop and arrival at the last stop.
- **Run time:** end minus start, in minutes. **Length:** `shape_dist_traveled` at the last stop
  minus at the first stop. The feed's `shape_dist_traveled` is in metres: its ratio to the shape
  length computed in EOV (EPSG:23700) is between 0.998 and 1.000 for every shape.
- **Time windows** (chosen from the weekday profile of trip starts, busiest hours 06 and 14):
  morning peak 06:00-08:00, afternoon peak 14:00-16:00, midday 09:00-12:00.
- **Headway statistics** per line and direction, from trip start times inside a window:
  number of trips; average headway = window length / trips; median and maximum gap between
  consecutive departures; gap CV = standard deviation / mean of the gaps (0 means perfectly even;
  needs at least 3 trips). Lines whose trips are all in one `direction_id` are circular or
  one-way variants; they appear with one direction only.
- **Stop place:** the parent station in `stops.txt`. Platforms on both sides of a road are merged.
  A **departure** is a stop time where boarding is allowed (`pickup_type` is not 1) and which is
  not the last stop of the trip.
- **Segment:** two consecutive stop places on a trip. `corridors_*.csv` merges both directions
  (for the map); `shared_segments_*.csv` keeps direction and lists segments used by at least two
  line numbers, with the combined headway statistics of all lines on that segment.

## 4. Resource baseline

- **Revenue vehicle-km:** sum of trip lengths. **Revenue vehicle-hours:** sum of run times.
  Neither includes deadhead runs, depot runs or layovers, which are not in the data.
- **Peak vehicles.** The GTFS has no `block_id`, so vehicle duties are estimated. Two numbers are
  reported for each parameter set:
  1. *Lower bound:* each trip occupies a bus from its start to its end plus the minimum layover.
     The largest number of overlapping trips is a lower bound: even with instant, free
     repositioning the timetable cannot be run with fewer buses.
  2. *Trip chaining:* trips are sorted by start time and each is given to an idle bus that ended
     its previous trip at least `min_layover` minutes earlier, at a terminal within `link_radius`
     metres (straight line in EOV). The nearest such bus is used; ties go to the one that has
     waited longest. If none qualifies, a new bus is added. A wait longer than `max_idle`
     (60 minutes) counts as parked, so the bus is not counted as in service during the wait.
     *Chained peak vehicles* is the largest number of buses in service at the same moment.
     *Chained blocks* is the number of separate bus duties the greedy chaining produced for the
     whole day; it is not a fleet size, because no depot runs between distant terminals are
     modelled.
- **Sensitivity.** Minimum layover 3, 5, 8, 10 minutes and link radius 100, 300, 800 metres are all
  reported in `resource_baseline_*.csv`. The default is 5 minutes and 300 metres.
- **Limitations.** The greedy chaining is a heuristic, not an optimum: it is not always monotone
  in the parameters (a wider radius can give a slightly higher peak). Real duties depend on depot
  location, driver shifts and breaks, deadheading, vehicle types and school runs, none of which
  are in the data. The two numbers should be read as a range. Phase 2 proposals must be compared
  with the same method and the same parameters.

## 5. Maps

`build_maps.py` draws each segment along the shape geometry of one trip that uses it, cut by
`shape_dist_traveled`, coloured and sized by trips per day (both directions). The stop map shows
departures per stop place for 07:00-08:00 and 10:00-11:00 as two layers; the popup lists the full
hourly profile and the lines. Base map: © OpenStreetMap contributors (ODbL). Timetable: KTI GTFS
(CC0). The HTML loads Leaflet from a CDN, so it needs an internet connection to display.
