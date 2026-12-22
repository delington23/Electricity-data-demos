"""Demo 5 - Estimate missing data, and prove how good the estimate is.

Job duty: develop new methods. Nice-to-have: forecasting, statistical modelling.

Many countries report late. This tests three simple estimates on years where
the answer is known, picks the best one, then fills the latest year.
"""
import pandas as pd

from common import countries, heading, load, save


def estimate(history, method):
    """history: table with one row per country-fuel and one column per year."""
    last, before = history.columns[-1], history.columns[-2]
    if method == "carry forward":
        guess = history[last]
    elif method == "repeat last change":
        guess = history[last] + (history[last] - history[before])
    elif method == "3-year average change":
        guess = history[last] + (history[last] - history[history.columns[-4]]) / 3
    else:
        raise ValueError(method)
    return guess.clip(lower=0)            # generation cannot be negative


METHODS = ["carry forward", "repeat last change", "3-year average change"]


def to_wide(generation):
    return countries(generation).pivot_table(index=["entity", "fuel"], columns="year", values="twh")


def backtest(wide, years):
    """Hide each year, estimate it from earlier years only, compare with the truth."""
    rows = []
    for year in years:
        history = wide[[y for y in range(year - 4, year)]].dropna()
        truth = wide[year].reindex(history.index).dropna()
        for method in METHODS:
            guess = estimate(history.loc[truth.index], method)
            rows.append({"year": year, "method": method,
                         "abs_error": (guess - truth).abs().sum(), "truth": truth.sum()})
    b = pd.DataFrame(rows).groupby("method")[["abs_error", "truth"]].sum()
    b["error_pct"] = b["abs_error"] / b["truth"] * 100
    return b.sort_values("error_pct")


def fill(wide, year, method):
    """Estimate `year` only for countries with nothing reported for it."""
    reported = set(wide[year].dropna().index.get_level_values("entity"))
    history = wide[[y for y in range(year - 4, year)]].dropna()
    history = history[~history.index.get_level_values("entity").isin(reported)]
    out = estimate(history, method).rename("twh").reset_index()
    out["year"], out["is_estimate"], out["method"] = year, True, method
    return out


if __name__ == "__main__":
    generation, totals = load("generation"), load("country_year")
    wide = to_wide(generation)
    latest = max(wide.columns)
    # Test on the last five years that nearly every country has reported.
    n = countries(totals).groupby("year")["entity"].nunique()
    complete = [int(y) for y in n[n >= 0.95 * n.max()].index][-5:]

    heading(f"Backtest on {complete[0]}-{complete[-1]} (lower error is better)")
    scores = backtest(wide, complete)
    print(scores.round(2).to_string())
    best = scores.index[0]

    heading(f"Filling {latest} with: {best}")
    filled = fill(wide, latest, best)
    reported = wide[latest].sum()
    world = totals[(totals["entity"] == "World") & (totals["year"] == latest)]["generation_twh"]
    print(f"Reported by {wide[latest].dropna().index.get_level_values('entity').nunique()} countries: {reported:,.0f} TWh")
    print(f"Estimated for {filled['entity'].nunique()} countries: {filled['twh'].sum():,.0f} TWh")
    if len(world):
        total = reported + filled["twh"].sum()
        print(f"Together {total:,.0f} TWh, published world total {world.iloc[0]:,.0f} TWh "
              f"({(total / world.iloc[0] - 1) * 100:+.2f}%)")
    skipped = sorted(set(wide.index.get_level_values("entity"))
                     - set(wide[latest].dropna().index.get_level_values("entity"))
                     - set(filled["entity"]))
    print(f"Not estimated, too little recent history: {len(skipped)} {skipped}")
    print()
    save(scores.round(3).reset_index(), "05_backtest.csv")
    save(filled.round(3), "05_estimates.csv")
