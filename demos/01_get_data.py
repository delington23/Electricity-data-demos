"""Demo 1 - Source and ingest.

Job duty: find and assess sources, build data pipelines.

  python demos/01_get_data.py                 real data saved in this repo, no key needed
  python demos/01_get_data.py --source api    live Ember API (needs EMBER_API_KEY)

Both routes finish with the same two tidy tables in data/clean/, so every
later demo works the same way whichever source you used.
"""
import argparse
import hashlib
import json
import os
import time
from datetime import datetime, timezone

import pandas as pd
import requests

from common import CLEAN, FUELS, RAW, SNAPSHOT, heading

API = "https://api.ember-energy.org/v1"
SNAPSHOT_FILE = SNAPSHOT / "owid_energy_2026-04.csv"

# Our World in Data column name -> fuel name used by Ember.
SNAPSHOT_FUELS = {
    "coal_electricity": "Coal",
    "gas_electricity": "Gas",
    "oil_electricity": "Other fossil",
    "nuclear_electricity": "Nuclear",
    "hydro_electricity": "Hydro",
    "wind_electricity": "Wind",
    "solar_electricity": "Solar",
    "biofuel_electricity": "Bioenergy",
    "other_renewable_exc_biofuel_electricity": "Other renewables",
}


def from_snapshot(path=SNAPSHOT_FILE):
    wide = pd.read_csv(path)
    wide = wide.rename(columns={
        "country": "entity", "iso_code": "code",
        "electricity_generation": "generation_twh",
        "electricity_demand": "demand_twh",
        "net_elec_imports": "net_imports_twh",
        "carbon_intensity_elec": "gco2_per_kwh"})
    wide["is_aggregate"] = wide["code"].isna()
    keys = ["entity", "code", "is_aggregate", "year"]
    # Wide to long: one row per country, year and fuel.
    generation = wide.melt(id_vars=keys, value_vars=list(SNAPSHOT_FUELS),
                           var_name="fuel", value_name="twh")
    generation["fuel"] = generation["fuel"].map(SNAPSHOT_FUELS)
    generation = generation.dropna(subset=["twh"])
    totals = wide[keys + ["generation_twh", "demand_twh", "net_imports_twh", "gco2_per_kwh"]]
    return generation, totals


def call_api(dataset, key, start, end):
    """One request. Returns rows, and checks none went missing on the way."""
    url = f"{API}/{dataset}/yearly"
    params = {"start_date": str(start), "end_date": str(end)}
    for attempt in range(4):
        # The key is a query parameter in Ember's API specification.
        reply = requests.get(url, params={**params, "api_key": key}, timeout=60)
        if reply.status_code == 429 or reply.status_code >= 500:
            time.sleep(2 ** attempt)      # busy: wait 1, 2, 4, 8 seconds
            continue
        break
    if reply.status_code != 200:
        # Never print reply.url: it contains the key.
        raise SystemExit(f"Ember API said {reply.status_code} for {dataset}. "
                         "Check the EMBER_API_KEY secret, then try again.")
    body = reply.json()
    rows = body["data"]
    expected = body.get("stats", {}).get("number_of_records")
    if expected is not None and int(expected) != len(rows):
        raise SystemExit(f"{dataset} {start}: API reports {expected} rows, received {len(rows)}")
    return rows


def fetch_all(dataset, key, first_year, last_year):
    rows = []
    for year in range(first_year, last_year + 1):   # small requests, easy to retry
        rows += call_api(dataset, key, year, year)
    if not rows:
        raise SystemExit(f"{dataset}: the API returned no rows")
    table = pd.DataFrame(rows)
    table.to_csv(RAW / f"ember_{dataset}.csv", index=False)
    print(f"{dataset}: {len(table)} rows")
    return table


def from_api(key, first_year, last_year):
    gen = fetch_all("electricity-generation", key, first_year, last_year)
    demand = fetch_all("electricity-demand", key, first_year, last_year)
    intensity = fetch_all("carbon-intensity", key, first_year, last_year)
    keys = ["entity", "code", "is_aggregate", "year"]

    def tidy(table):
        table = table.rename(columns={"entity_code": "code", "is_aggregate_entity": "is_aggregate"})
        table["year"] = table["date"].astype(str).str[:4].astype(int)
        return table

    gen, demand, intensity = tidy(gen), tidy(demand), tidy(intensity)

    names = {fuel.lower(): fuel for fuel in FUELS}
    series = gen["series"].str.strip().str.lower()
    is_fuel = series.isin(names)
    # Ember lists net imports beside the fuels, but trade is not generation.
    # Keep it apart so it never inflates a country's total.
    is_imports = series == "net imports"
    unknown = sorted(set(gen.loc[~is_fuel & ~is_imports & ~gen["is_aggregate_series"].astype(bool), "series"]))
    if unknown:
        raise SystemExit(f"The API sent series this script does not know: {unknown}. "
                         "Decide whether each is a fuel before adding it to FUELS.")
    generation = gen[is_fuel].copy()
    generation["fuel"] = series[is_fuel].map(names)
    generation = generation.rename(columns={"generation_twh": "twh"})[keys + ["fuel", "twh"]]
    generation = generation.dropna(subset=["twh"])

    published = gen[series == "total generation"][keys + ["generation_twh"]]
    if published.empty:                       # no published total: add up the fuels
        print("Note: no published total found, so the fuels-sum-to-total check proves nothing here")
        published = (generation.groupby(keys, dropna=False)["twh"].sum()
                     .rename("generation_twh").reset_index())
    imports = gen[is_imports].rename(columns={"generation_twh": "net_imports_twh"})
    totals = (published
              .merge(imports[["entity", "year", "net_imports_twh"]], on=["entity", "year"], how="left")
              .merge(demand[["entity", "year", "demand_twh"]], on=["entity", "year"], how="left")
              .merge(intensity[["entity", "year", "emissions_intensity_gco2_per_kwh"]],
                     on=["entity", "year"], how="left")
              .rename(columns={"emissions_intensity_gco2_per_kwh": "gco2_per_kwh"}))
    return generation, totals


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["snapshot", "api"], default="snapshot")
    parser.add_argument("--first-year", type=int, default=2015)
    parser.add_argument("--last-year", type=int, default=datetime.now().year - 1)
    args = parser.parse_args()

    heading(f"Getting data from: {args.source}")
    if args.source == "api":
        key = os.environ.get("EMBER_API_KEY", "").strip()
        if not key:
            raise SystemExit("EMBER_API_KEY is not set. See 'Add your API key' in the README.")
        generation, totals = from_api(key, args.first_year, args.last_year)
        source = API
    else:
        generation, totals = from_snapshot()
        source = SNAPSHOT_FILE.name

    generation.to_csv(CLEAN / "generation.csv", index=False)
    totals.to_csv(CLEAN / "country_year.csv", index=False)

    # Provenance: where the data came from, when, and a fingerprint of the file.
    record = {
        "source": source,
        "retrieved_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "generation_rows": len(generation),
        "country_year_rows": len(totals),
        "years": [int(totals["year"].min()), int(totals["year"].max())],
        "sha256_generation": hashlib.sha256((CLEAN / "generation.csv").read_bytes()).hexdigest(),
    }
    (CLEAN / "provenance.json").write_text(json.dumps(record, indent=2))
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
