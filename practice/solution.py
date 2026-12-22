"""One way to solve the practice task. Run: python practice/solution.py"""
from pathlib import Path

import pandas as pd

HERE = Path(__file__).parent
NAMES = {"UK": "United Kingdom", "Türkiye": "Turkey", "Korea, Rep.": "South Korea"}
KEYS = ["country", "year", "fuel"]


def tidy_a():
    a = pd.read_csv(HERE / "source_a.csv", na_values=["n/a"])
    a = a.melt(id_vars=["country", "fuel"], var_name="year", value_name="twh_a")
    a["year"] = a["year"].astype(int)
    return a


def tidy_b(log):
    b = pd.read_csv(HERE / "source_b.csv")
    log.append(f"B: removed {int((b['country'] == 'All countries').sum())} 'All countries' total rows (double-counting)")
    b = b[b["country"] != "All countries"]
    log.append(f"B: removed {int(b.duplicated().sum())} exact duplicate rows")
    b = b.drop_duplicates()
    b["country"] = b["country"].replace(NAMES)
    b["fuel"] = b["fuel"].str.title()
    b["twh_b"] = b["generation_gwh"] / 1000
    log.append("B: converted GWh to TWh and matched three country names to source A")
    return b[KEYS + ["twh_b"]]


def solve():
    log = []
    m = tidy_a().merge(tidy_b(log), on=KEYS, how="outer", validate="one_to_one")
    m["twh"], m["source_used"] = m["twh_a"], "A"

    missing = m["twh_a"].isna()
    m.loc[missing, ["twh", "source_used"]] = m.loc[missing, "twh_b"].to_frame("twh").assign(s="B").values
    for r in m[missing].itertuples():
        log.append(f"A: {r.country} {r.fuel} {r.year} was 'n/a'; used B ({r.twh_b:.2f} TWh)")

    # Where the sources disagree, the neighbouring years decide which is believable.
    differ = m[(m["twh_a"] - m["twh_b"]).abs() > 0.02]
    for i, r in differ.iterrows():
        near = m[(m["country"] == r["country"]) & (m["fuel"] == r["fuel"])
                 & (m["year"].sub(r["year"]).abs() == 1)]["twh_a"].mean()
        use = "A" if abs(r["twh_a"] - near) <= abs(r["twh_b"] - near) else "B"
        m.loc[i, "twh"], m.loc[i, "source_used"] = r[f"twh_{use.lower()}"], use
        log.append(f"{r['country']} {r['fuel']} {r['year']}: A={r['twh_a']:.2f}, B={r['twh_b']:.2f}, "
                   f"neighbouring years average {near:.2f}; used {use}")
    m["twh"] = m["twh"].astype(float)

    ws = (m[m["fuel"].isin(["Wind", "Solar"])]
          .pivot_table(index="country", columns="year", values="twh", aggfunc="sum"))
    growth = (ws[2024] - ws[2019]).sort_values(ascending=False).round(1)
    return m, log, growth


if __name__ == "__main__":
    table, log, growth = solve()
    print("Problems found and what was done:")
    for line in log:
        print(" -", line)
    print(f"\nRows in the final table: {len(table)} (expected 6 countries x 6 years x 4 fuels = 144)")
    print("\nWind and solar growth 2019 to 2024, TWh:")
    print(growth.to_string())
