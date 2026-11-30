"""One-off developer script: download UCI Dry Bean and write data/scenario/dry_bean.csv.

Run: uv run --with pandas --with openpyxl python backend/scripts/fetch_dry_bean.py [local.zip]
Runtime code never touches the network; the resulting CSV is committed.
"""

import io
import sys
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

URL = "https://archive.ics.uci.edu/static/public/602/dry+bean+dataset.zip"
OUT = Path(__file__).resolve().parents[2] / "data" / "scenario" / "dry_bean.csv"


def main() -> None:
    if len(sys.argv) > 1:  # optional: path to an already-downloaded zip
        archive = zipfile.ZipFile(sys.argv[1])
    else:
        with urllib.request.urlopen(URL, timeout=600) as resp:
            archive = zipfile.ZipFile(io.BytesIO(resp.read()))
    name = next(n for n in archive.namelist() if n.lower().endswith(".xlsx"))
    df = pd.read_excel(io.BytesIO(archive.read(name)), engine="openpyxl")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT, index=False)
    print(f"wrote {OUT} shape={df.shape}")


if __name__ == "__main__":
    main()
