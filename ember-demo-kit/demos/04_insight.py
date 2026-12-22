"""Demo 4 - Analysis and one clear chart.

Job duty: produce analysis and trend insights for reports and social content.

Question: did clean power grow faster than demand?
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from common import CLEAN_FUELS, RENEWABLES, RESULTS, heading, load, save

INK, GREY, GRID, BLUE, ORANGE = "#191919", "#666666", "#e7e7e7", "#257de0", "#f47230"


def growth(generation, totals, place):
    """Yearly change in demand, clean power and fossil power, in TWh."""
    fuels = (generation[generation["entity"] == place]
             .pivot_table(index="year", columns="fuel", values="twh", aggfunc="sum").fillna(0))
    if fuels.empty:
        raise SystemExit(f"No data for {place!r}. Check the spelling.")
    clean = [f for f in CLEAN_FUELS if f in fuels]
    out = fuels[clean].sum(axis=1).rename("clean_twh").to_frame()
    out["fossil_twh"] = fuels.drop(columns=clean).sum(axis=1)
    out["demand_twh"] = totals[totals["entity"] == place].set_index("year")["demand_twh"]
    for name in ("demand", "clean", "fossil"):
        out[f"{name}_change"] = out[f"{name}_twh"].diff()
    out["renewables_pct"] = (fuels[[f for f in RENEWABLES if f in fuels]].sum(axis=1)
                             / fuels.sum(axis=1) * 100)
    out["coal_pct"] = fuels["Coal"] / fuels.sum(axis=1) * 100 if "Coal" in fuels else 0.0
    return out.reset_index()


def chart(table, place, path):
    t = table.dropna(subset=["demand_change"]).tail(10)
    last = t.iloc[-1]
    beat = last["clean_change"] >= last["demand_change"]
    fig, ax = plt.subplots(figsize=(9, 5), dpi=150)
    x, w = range(len(t)), 0.38
    ax.bar([i - w / 2 for i in x], t["demand_change"], w * 0.94, color=ORANGE, label="Demand growth")
    ax.bar([i + w / 2 for i in x], t["clean_change"], w * 0.94, color=BLUE, label="Clean power growth")
    ax.axhline(0, color="#c2c2c2", lw=1)
    ax.set_xticks(list(x), t["year"].astype(int))
    ax.set_ylabel("Change on previous year (TWh)", color=GREY)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=GREY, length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    i = len(t) - 1
    for dx, v in ((-w / 2, last["demand_change"]), (w / 2, last["clean_change"])):
        ax.annotate(f"{v:+,.1f}" if abs(v) < 100 else f"{v:+,.0f}", (i + dx, v), ha="center", color=INK, fontsize=7.5,
                    va="bottom" if v >= 0 else "top", xytext=(0, 3 if v >= 0 else -3),
                    textcoords="offset points")
    word = "faster" if beat else "more slowly"
    fig.text(0.02, 0.95, f"{place}: clean power grew {word} than demand in {int(last['year'])}",
             fontsize=13, weight="bold", color=INK)
    ax.legend(frameon=False, loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, labelcolor=GREY)
    fig.text(0.02, 0.015, "Data: Ember and Energy Institute, via Our World in Data or the Ember API. "
             "Clean = nuclear and renewables.", fontsize=8, color=GREY)
    fig.subplots_adjust(top=0.84, bottom=0.12, left=0.1, right=0.98)
    fig.savefig(path)
    plt.close(fig)


if __name__ == "__main__":
    generation, totals = load("generation"), load("country_year")
    for place in ("World", "United Kingdom"):
        table = growth(generation, totals, place).round(1)
        heading(f"{place}: last five years")
        print(table.tail(5)[["year", "demand_twh", "demand_change", "clean_change",
                             "fossil_change", "renewables_pct", "coal_pct"]].to_string(index=False))
        name = place.lower().replace(" ", "_")
        save(table, f"04_growth_{name}.csv")
        chart(table, place, RESULTS / f"04_growth_{name}.png")
        print(f"Saved results/04_growth_{name}.png")
