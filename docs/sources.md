# Data sources

Status as of 2026-12-12. "Checked" means the file was downloaded and inspected; "found" means only the page was seen.

## Timetable (supply)

| Source | What | Access | Licence | Status |
|---|---|---|---|---|
| KTI public GTFS | National Volánbusz / MÁV bus timetable including the Nyíregyháza local network (`agency_id hkir_V-17206`) with shapes | Direct: https://gtfs.kti.hu/public-gtfs/volanbusz_gtfs.zip | CC0-1.0 (per Transitland Atlas, `feeds/kti.hu.dmfr.json`) | Checked. Publisher Delta Systems Kft., valid 2026-12-12 to 2027-03-12 |
| MÁV-csoport GTFS | Rail timetable (needed for train connections at Nyíregyháza station); bus also offered | Free, after filling in the form at https://www.mavcsoport.hu/gtfs-igenybejelento (owner must do this) | See MÁV terms on download | Found, not yet requested |
| Realtime (GTFS-RT) | Possible source for delays (`trip_realtime_id` exists in trips.txt) | Look at the Hungarian National Access Point (napportal.kozut.hu) and MÁV developer pages | Unknown | Not checked |

## Population and destinations (demand proxies)

| Source | What | Access | Licence | Status |
|---|---|---|---|---|
| KSH INSPIRE grid | Resident population and dwelling stock per 1 km², 2022 census | https://ksh.hu/inspire_eng (XLSX) | KSH terms, credit KSH | Found, not downloaded. Coarse for a city of about 116 000 people |
| KSH census database | Settlement-level and possibly finer census tables | https://nepszamlalas2022.ksh.hu/ | KSH terms | Found, finer breakdown for Nyíregyháza not confirmed |
| OpenStreetMap | Buildings, residential areas, schools, hospital, industrial areas, shops; walking network | Geofabrik extract (hungary-latest.osm.pbf) or Overpass / osmnx | ODbL, credit "© OpenStreetMap contributors" | Not checked. Overpass did not respond during the first check, so completeness for Nyíregyháza is unknown |

## Context (not data)

- Recent network changes, from MÁV-csoport announcements: a network rework on 2025-09-01, adjustments based on passenger counts in summer 2025, minor weekday changes on 2026-09-01, and a new timetable on 2026-12-13. Example: https://www.mavcsoport.hu/mav-csoport/ettol-tanevtol-jobb-lesz-buszozas-nyiregyhazan
- Operator local timetable pages: https://helyimenetrend.mavcsoport.hu/hu/menetrendek/helyi-jaratok/nyiregyhaza
- City strategy: Nyíregyháza Fenntartható Városfejlesztési Stratégia 2021-2027 (https://uj.nyiregyhaza.hu/lib/fooldal/230222_fvs.pdf); an older transport development plan (https://uj.nyiregyhaza.hu/lib/fooldal/140205_kozlekedesiterv.pdf). No dedicated SUMP was found.

## Not public

- Ridership counts, ticket and pass data, vehicle blocks and driver duties. These exist at the operator. Asking for them later is a reason to contact the city or the operator.
