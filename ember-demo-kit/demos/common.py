"""Shared settings and small helpers used by every demo."""
from pathlib import Path
import sys

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SNAPSHOT = ROOT / "data" / "snapshot"
RAW = ROOT / "data" / "raw"
CLEAN = ROOT / "data" / "clean"
RESULTS = ROOT / "results"
for folder in (RAW, CLEAN, RESULTS):
    folder.mkdir(parents=True, exist_ok=True)

# The nine fuel types used in Ember's methodology.
FUELS = ["Coal", "Gas", "Other fossil", "Nuclear", "Hydro",
         "Wind", "Solar", "Bioenergy", "Other renewables"]
CLEAN_FUELS = ["Nuclear", "Hydro", "Wind", "Solar", "Bioenergy", "Other renewables"]
RENEWABLES = ["Hydro", "Wind", "Solar", "Bioenergy", "Other renewables"]


def load(name):
    """Read a clean table made by demo 01."""
    path = CLEAN / f"{name}.csv"
    if not path.exists():
        sys.exit("No clean data yet. Run this first:  python demos/01_get_data.py")
    return pd.read_csv(path)


def countries(table):
    """Keep real countries only. Mixing in 'World' or 'EU' double-counts."""
    return table[~table["is_aggregate"]].copy()


def save(table, name):
    path = RESULTS / name
    table.to_csv(path, index=False)
    print(f"Saved results/{name} ({len(table)} rows)")


def heading(text):
    print(f"\n=== {text} ===")
