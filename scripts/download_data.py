"""Download the open datasets this project uses into data/raw/.

Usage (from the repo root):
    uv run python scripts/download_data.py

Only sources with a public, direct download are fetched here. Sources that
need a form or a manual step are listed in docs/sources.md.
"""

from __future__ import annotations

import datetime as dt
import pathlib
import urllib.request

RAW = pathlib.Path(__file__).resolve().parents[1] / "data" / "raw"

SOURCES = {
    # National Volánbusz / MÁV bus GTFS, published by KTI, licence CC0-1.0.
    # Contains the Nyíregyháza local network as agency_id "hkir_V-17206".
    "volanbusz_gtfs_{date}.zip": "https://gtfs.kti.hu/public-gtfs/volanbusz_gtfs.zip",
}


def download(url: str, target: pathlib.Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "nyiregy-kozlekedes research script"})
    with urllib.request.urlopen(req, timeout=300) as resp, open(target, "wb") as out:
        while chunk := resp.read(1 << 20):
            out.write(chunk)


def main() -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    today = dt.date.today().strftime("%Y%m%d")
    for pattern, url in SOURCES.items():
        target = RAW / pattern.format(date=today)
        if target.exists():
            print(f"skip  {target.name} (already there)")
            continue
        print(f"get   {url}")
        download(url, target)
        print(f"saved {target.name} ({target.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
