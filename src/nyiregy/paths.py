"""Project paths. Everything is resolved from the repo root, so scripts work from any cwd."""

from __future__ import annotations

import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"
OUTPUTS = ROOT / "outputs"
MAPS = OUTPUTS / "maps"
FIGURES = OUTPUTS / "figures"

GTFS_ZIP = RAW / "volanbusz_gtfs_20261212.zip"
AGENCY_ID = "hkir_V-17206"
GTFS_SUBSET = INTERIM / "gtfs_nyiregyhaza"
