"""Demo 3 - Reconcile two versions of the same dataset.

Job duty: maintain datasets after release.

Compares the July 2025 and April 2026 releases in data/snapshot/. The same
country and year can change between releases. This finds the changes that
matter and shows which fuel caused each one.
"""
import importlib

import pandas as pd

from common import SNAPSHOT, countries, heading, save

get_data = importlib.import_module("01_get_data")
KEYS = ["entity", "year"]


def compare(old_total, new_total, min_twh=1.0, min_pct=2.0):
    both = old_total.merge(new_total, on=KEYS, suffixes=("_old", "_new"))
    both["change_twh"] = both["generation_twh_new"] - both["generation_twh_old"]
    both["change_pct"] = both["change_twh"] / both["generation_twh_old"] * 100
    big = both[(both["change_twh"].abs() >= min_twh) & (both["change_pct"].abs() >= min_pct)]
    return both, big.sort_values("change_twh", key=abs, ascending=False)


def main_fuel(old_fuel, new_fuel, rows):
    """For each changed row, name the fuel with the biggest change."""
    m = old_fuel.merge(new_fuel, on=KEYS + ["fuel"], suffixes=("_old", "_new"), how="outer")
    m = m.merge(rows[KEYS], on=KEYS)
    # A blank is not a zero. If a fuel is reported in only one release, its
    # change is unknown, so no fuel can be blamed for that country and year.
    m["one_sided"] = m["twh_new"].isna() | m["twh_old"].isna()
    incomplete = m.groupby(KEYS)["one_sided"].any().rename("incomplete").reset_index()
    m["fuel_change_twh"] = m["twh_new"] - m["twh_old"]
    m = m.dropna(subset=["fuel_change_twh"])
    m = m.loc[m.groupby(KEYS)["fuel_change_twh"].apply(lambda s: s.abs().idxmax())]
    out = (rows.merge(m[KEYS + ["fuel", "fuel_change_twh"]], on=KEYS, how="left")
           .merge(incomplete, on=KEYS, how="left"))
    out["incomplete"] = out["incomplete"].eq(True)
    out.loc[out["incomplete"], ["fuel", "fuel_change_twh"]] = [None, float("nan")]
    # One fuel moving far more than the total means another fuel moved the other
    # way: a possible reclassification, not new electricity.
    swap = out["fuel_change_twh"].abs() > 2 * out["change_twh"].abs()
    out["note"] = swap.map({True: "possible fuel reclassification", False: ""})
    out.loc[out["incomplete"], "note"] = "fuel detail missing in one release"
    return out.drop(columns="incomplete")


if __name__ == "__main__":
    old_fuel, old_total = map(countries, get_data.from_snapshot(SNAPSHOT / "owid_energy_2025-07.csv"))
    new_fuel, new_total = map(countries, get_data.from_snapshot(SNAPSHOT / "owid_energy_2026-04.csv"))
    cols = KEYS + ["generation_twh"]
    both, big = compare(old_total[cols], new_total[cols])
    big = main_fuel(old_fuel, new_fuel, big).round(2)

    heading("Overlap")
    print(f"Country-years in both releases: {len(both)}")
    print(f"Changed by at least 1 TWh and 2%: {len(big)}")
    heading("Which years were revised")
    print(big.groupby("year").size().rename("revisions").to_string())
    heading("Ten largest revisions")
    print(big.head(10)[["entity", "year", "generation_twh_old", "generation_twh_new",
                        "change_pct", "fuel", "fuel_change_twh", "note"]].to_string(index=False))
    print()
    save(big, "03_revisions.csv")
