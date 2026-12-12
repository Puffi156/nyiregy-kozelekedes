"""Read the national GTFS zip in a streaming way and load the Nyíregyháza subset.

The national feed is about 650 MB unzipped (shapes.txt alone is about 430 MB), so the large
files are read from inside the zip in chunks and filtered on the fly. Nothing is extracted.
"""

from __future__ import annotations

import datetime as dt
import pathlib
import zipfile
from collections.abc import Iterable

import pandas as pd

from nyiregy.paths import GTFS_SUBSET

# Columns that must stay text (IDs, dates, times). Everything else is parsed by pandas.
TEXT_COLUMNS = {
    "agency_id", "route_id", "trip_id", "service_id", "shape_id", "stop_id", "parent_station",
    "route_short_name", "trip_short_name", "trip_realtime_id", "arrival_time", "departure_time",
    "date", "start_date", "end_date", "platform_code", "route_color", "route_text_color",
}

TABLES = ("routes", "trips", "stop_times", "stops", "calendar", "calendar_dates", "shapes")


def _dtypes(columns: Iterable[str]) -> dict[str, str]:
    return {c: "string" for c in columns if c in TEXT_COLUMNS}


def read_member(zf: zipfile.ZipFile, name: str) -> pd.DataFrame:
    """Read one small GTFS file completely."""
    with zf.open(f"{name}.txt") as fh:
        header = pd.read_csv(fh, nrows=0, encoding="utf-8-sig").columns
    with zf.open(f"{name}.txt") as fh:
        return pd.read_csv(fh, dtype=_dtypes(header), encoding="utf-8-sig", keep_default_na=False,
                           na_values=[""])


def read_member_filtered(
    zf: zipfile.ZipFile, name: str, column: str, keep: set[str], chunksize: int = 500_000
) -> pd.DataFrame:
    """Stream a large GTFS file in chunks and keep only rows whose `column` is in `keep`."""
    with zf.open(f"{name}.txt") as fh:
        header = pd.read_csv(fh, nrows=0, encoding="utf-8-sig").columns
    parts = []
    with zf.open(f"{name}.txt") as fh:
        reader = pd.read_csv(fh, dtype=_dtypes(header), encoding="utf-8-sig", chunksize=chunksize,
                             keep_default_na=False, na_values=[""])
        for chunk in reader:
            part = chunk[chunk[column].isin(keep)]
            if len(part):
                parts.append(part)
    if not parts:
        return pd.DataFrame(columns=header)
    return pd.concat(parts, ignore_index=True)


def load_subset(directory: pathlib.Path = GTFS_SUBSET) -> dict[str, pd.DataFrame]:
    """Load the filtered Nyíregyháza tables written by scripts/filter_gtfs.py."""
    return {t: pd.read_parquet(directory / f"{t}.parquet") for t in TABLES}


def active_services(calendar: pd.DataFrame, calendar_dates: pd.DataFrame, day: dt.date) -> set[str]:
    """Service IDs running on `day`, following the GTFS rules for calendar and calendar_dates."""
    ymd = day.strftime("%Y%m%d")
    weekday = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")[
        day.weekday()
    ]
    cal = calendar[
        (calendar["start_date"] <= ymd) & (calendar["end_date"] >= ymd) & (calendar[weekday] == 1)
    ]
    services = set(cal["service_id"])
    exc = calendar_dates[calendar_dates["date"] == ymd]
    services |= set(exc.loc[exc["exception_type"] == 1, "service_id"])
    services -= set(exc.loc[exc["exception_type"] == 2, "service_id"])
    return services


def gtfs_time_to_seconds(series: pd.Series) -> pd.Series:
    """Convert GTFS HH:MM:SS (hours may exceed 24) to seconds after midnight."""
    parts = series.str.split(":", expand=True).astype("int64")
    return parts[0] * 3600 + parts[1] * 60 + parts[2]
