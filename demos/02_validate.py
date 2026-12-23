"""Demo 2 - Validate before you publish.

Job duty: validate data from multiple sources.

Two kinds of rule:
  FAIL    the number cannot be right. Do not publish.
  REVIEW  the number is unusual. A person checks it; nothing is deleted.
"""
import pandas as pd

from common import FUELS, countries, heading, load, save


def finding(rule, level, rows, detail):
    out = rows[["entity", "year"]].copy()
    out.insert(0, "rule", rule)
    out.insert(1, "level", level)
    out["detail"] = detail
    return out


def check(generation, totals):
    """Run every rule. Returns (summary, exceptions)."""
    found, summary = [], []

    def add(rule, level, rows, detail, tested):
        found.append(finding(rule, level, rows, detail))
        summary.append({"rule": rule, "level": level, "tested": tested, "exceptions": len(rows)})

    # 1. One row per country, year and fuel.
    bad = generation[generation.duplicated(["entity", "year", "fuel"], keep=False)]
    add("Duplicate rows", "FAIL", bad, bad["fuel"], len(generation))

    # 2. Generation cannot be negative.
    bad = generation[generation["twh"] < 0]
    add("Negative generation", "FAIL", bad,
        bad["fuel"] + " " + bad["twh"].astype(str) + " TWh", len(generation))

    # 3. The fuels must add up to the total (allowing for rounding).
    fuel_sum = generation.groupby(["entity", "year"])["twh"].sum().rename("fuel_sum").reset_index()
    t = totals.merge(fuel_sum, on=["entity", "year"], how="left")
    gap = (t["fuel_sum"] - t["generation_twh"]).abs()
    bad = t[(gap > 0.1) & (gap > 0.01 * t["generation_twh"])]
    add("Fuels do not sum to total", "FAIL", bad,
        "fuels " + bad["fuel_sum"].round(2).astype(str) + " vs total "
        + bad["generation_twh"].round(2).astype(str), int(t["fuel_sum"].notna().sum()))

    # 4. Demand = generation + net imports.
    t = totals.dropna(subset=["demand_twh", "net_imports_twh", "generation_twh"])
    gap = (t["generation_twh"] + t["net_imports_twh"] - t["demand_twh"]).abs()
    bad = t[(gap > 0.1) & (gap > 0.01 * t["demand_twh"])]
    add("Demand does not balance", "FAIL", bad, "gap over 1%", len(t))

    # 5. Carbon intensity: negative is impossible. Very high is unusual but can
    #    be real, because lifecycle factors include methane leaks from gas supply.
    t = totals.dropna(subset=["gco2_per_kwh"])
    bad = t[t["gco2_per_kwh"] < 0]
    add("Negative carbon intensity", "FAIL", bad, bad["gco2_per_kwh"].astype(str), len(t))
    bad = countries(t)[lambda d: d["gco2_per_kwh"] > 1000]
    add("Very high carbon intensity", "REVIEW", bad,
        bad["gco2_per_kwh"].astype(str) + " gCO2/kWh", len(t))

    # 6. Missing years in the middle of a country's record.
    t = countries(totals).sort_values(["entity", "year"])
    step = t.groupby("entity")["year"].diff()
    bad = t[step > 1]
    add("Gap in years", "REVIEW", bad,
        (step[step > 1] - 1).astype(int).astype(str) + " year(s) missing before this", len(t))

    # 7. Big year-on-year jump in a fuel that matters to that country.
    g = countries(generation).sort_values(["entity", "fuel", "year"])
    group = g.groupby(["entity", "fuel"])
    g["before"] = group["twh"].shift()
    g = g[group["year"].diff() == 1]
    change = g["twh"] - g["before"]
    size = totals[["entity", "year", "generation_twh"]]
    g = g.assign(change=change).merge(size, on=["entity", "year"], how="left")
    bad = g[(g["change"].abs() > 5) & (g["change"].abs() > 0.15 * g["generation_twh"])]
    add("Large jump in one year", "REVIEW", bad,
        bad["fuel"] + " " + bad["before"].round(1).astype(str) + " to "
        + bad["twh"].round(1).astype(str) + " TWh", len(g))
   
  
    # 8. Exactly the same value two years running: possibly last year's figure
    #    copied forward because the new one had not arrived.
    bad = g[(g["twh"] == g["before"]) & (g["twh"] >= 1)]
    add("Same value as last year", "REVIEW", bad,
        bad["fuel"] + " " + bad["twh"].astype(str) + " TWh in both years", len(g))
  
    return pd.DataFrame(summary), pd.concat(found, ignore_index=True)


def coverage(totals, years=5):
    """How many countries report each year. Late reporters distort totals."""
    c = countries(totals).dropna(subset=["generation_twh"])
    out = c.groupby("year")["entity"].nunique().rename("countries").reset_index()
    out["share_of_peak_pct"] = (out["countries"] / out["countries"].max() * 100).round(1)
    return out.tail(years)


if __name__ == "__main__":
    generation, totals = load("generation"), load("country_year")
    summary, exceptions = check(generation, totals)
    heading("Rule results")
    print(summary.to_string(index=False))
    heading("Coverage: countries reporting each year")
    print(coverage(totals).to_string(index=False))
    heading("First exceptions")
    print(exceptions.head(15).to_string(index=False) if len(exceptions) else "None")
    print()
    save(summary, "02_rule_summary.csv")
    save(exceptions, "02_exceptions.csv")
    fails = summary[(summary["level"] == "FAIL") & (summary["exceptions"] > 0)]
    print("\nDecision:", "DO NOT PUBLISH until FAIL rows are fixed" if len(fails)
          else "No FAIL rules broken. Review the flagged rows, then publish.")
