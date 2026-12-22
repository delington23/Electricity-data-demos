"""Builds the two practice files from real data, then plants known errors in them."""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
FUELS = {"coal_electricity": "Coal", "gas_electricity": "Gas",
         "wind_electricity": "Wind", "solar_electricity": "Solar"}
PLACES = ["United Kingdom", "Germany", "Spain", "Poland", "Turkey", "South Korea"]

d = pd.read_csv(HERE.parent / "data" / "snapshot" / "owid_energy_2026-04.csv")
d = d[d["country"].isin(PLACES) & d["year"].between(2019, 2024)]
long = d.melt(id_vars=["country", "year"], value_vars=list(FUELS), var_name="fuel", value_name="twh")
long["fuel"] = long["fuel"].map(FUELS)

# Source A: TWh, wide by year.
a = long.pivot_table(index=["country", "fuel"], columns="year", values="twh").round(2).reset_index()
a.columns = [str(c) for c in a.columns]
a = a.astype({str(y): object for y in range(2019, 2025)})
a.loc[(a["country"] == "Spain") & (a["fuel"] == "Wind"), "2022"] = "n/a"            # missing as text
cell = (a["country"] == "Poland") & (a["fuel"] == "Coal")
a.loc[cell, "2021"] = round(float(a.loc[cell, "2021"].iloc[0]) * 10, 2)              # decimal slip
a.to_csv(HERE / "source_a.csv", index=False)

# Source B: GWh, long, different names.
b = long.copy()
b["generation_gwh"] = (b.pop("twh") * 1000).round(0)
b["country"] = b["country"].replace({"United Kingdom": "UK", "Turkey": "Türkiye", "South Korea": "Korea, Rep."})
b["fuel"] = b["fuel"].str.upper()
b.loc[(b["country"] == "Germany") & (b["fuel"] == "SOLAR") & (b["year"] == 2023), "generation_gwh"] *= -1  # sign error
total = b.groupby(["year", "fuel"], as_index=False)["generation_gwh"].sum().assign(country="All countries")
b = pd.concat([b, b[(b["country"] == "UK") & (b["year"] == 2020)], total])          # duplicates + aggregate
b[["country", "year", "fuel", "generation_gwh"]].sample(frac=1, random_state=7).to_csv(
    HERE / "source_b.csv", index=False)
