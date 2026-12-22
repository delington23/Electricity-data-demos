"""Demo 8 - Check against an independent source.

Job duty: validate data from multiple sources.

Demo 2 asks "does the data agree with itself?". This asks "does it agree with
someone else?". Generation, net imports and demand for the UK are compared with
the government's Digest of UK Energy Statistics (DUKES).
"""
import json

import pandas as pd

from common import CLEAN, SNAPSHOT, heading, load, save

MEASURES = ["generation_twh", "net_imports_twh", "demand_twh"]
TOLERANCE = 3.0     # TWh, about 1% of UK demand: allows for rounding and definitions


def compare(totals, official, tolerance=TOLERANCE):
    """One row per year and measure, with the gap and a result."""
    ours = totals[totals["entity"] == "United Kingdom"][["year"] + MEASURES]
    a = ours.melt("year", var_name="measure", value_name="dataset")
    b = official[["year"] + MEASURES].melt("year", var_name="measure", value_name="official")
    m = b.merge(a, on=["year", "measure"], how="left")
    m["gap"] = m["dataset"] - m["official"]

    def result(row):
        if pd.isna(row["official"]):
            return "no official figure"
        if pd.isna(row["dataset"]):
            return "missing from dataset"
        return "agrees" if abs(row["gap"]) <= tolerance else "DIFFERS"

    m["result"] = m.apply(result, axis=1)
    m["measure"] = pd.Categorical(m["measure"], MEASURES, ordered=True)
    return m.sort_values(["measure", "year"]).reset_index(drop=True)


def conclusion(m):
    """Say which measure is behind a gap in demand, using the results only."""
    differs = {name: int(((m["measure"] == name) & (m["result"] == "DIFFERS")).sum())
               for name in MEASURES}
    absent = (m["result"] == "missing from dataset").any()
    if absent:
        return "Some figures are missing from the dataset, so the comparison is incomplete."
    if not any(differs.values()):
        return "Everything agrees with the official figures within the tolerance."
    if differs["net_imports_twh"] and not differs["generation_twh"]:
        return ("Generation agrees but net imports do not. The gap comes from net imports. "
                "This shows where the gap is, not why it is there.")
    if differs["generation_twh"] and not differs["net_imports_twh"]:
        return "Net imports agree but generation does not. The gap comes from generation."
    return "More than one measure differs. Check definitions before going further."


if __name__ == "__main__":
    totals = load("country_year")
    official = pd.read_csv(SNAPSHOT / "uk_official.csv")
    source = json.loads((CLEAN / "provenance.json").read_text())["source"]
    m = compare(totals, official)

    heading("United Kingdom: dataset against government figures (TWh)")
    print(f"Dataset: {source}\n")
    print(m.round(1).to_string(index=False))
    heading("Conclusion")
    print(conclusion(m))
    print()
    save(m.round(2), "08_uk_official_check.csv")
