"""Demo 7 - Put it on a map. Your GIS advantage.

Joins carbon intensity to country boundaries, reports what did not match,
and writes a PNG and a GeoPackage you can open in QGIS.
"""
import geopandas as gpd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import BoundaryNorm, ListedColormap
from matplotlib.patches import Patch

from common import RESULTS, SNAPSHOT, countries, heading, load, save

BREAKS = [0, 100, 250, 400, 550, 2000]
COLOURS = ["#84b9f3", "#519ced", "#257de0", "#1757ac", "#0e3d7e"]


def latest_values(totals, oldest):
    """Each country's most recent value, but nothing older than `oldest`."""
    t = countries(totals).dropna(subset=["gco2_per_kwh"])
    t = t[t["year"] >= oldest].sort_values("year")
    return t.groupby("code").tail(1)[["code", "entity", "year", "gco2_per_kwh"]]


if __name__ == "__main__":
    totals = load("country_year")
    newest = int(totals["year"].max())
    values = latest_values(totals, newest - 3)
    shapes = gpd.read_file(SNAPSHOT / "countries_110m.gpkg")
    joined = shapes.merge(values, left_on="iso_code", right_on="code", how="left")

    heading("Join check")
    no_data = joined[joined["gco2_per_kwh"].isna()]["name"].tolist()
    no_shape = values[~values["code"].isin(shapes["iso_code"])]
    print(f"Boundaries: {len(shapes)}, matched: {joined['gco2_per_kwh'].notna().sum()}")
    print(f"Boundary but no data: {no_data}")
    print(f"Data but no boundary (small places missing from the 1:110m map): {len(no_shape)}")
    heading("Year used")
    print(values["year"].value_counts().sort_index(ascending=False).to_string())

    # EPSG:8857 (Equal Earth) keeps areas true, so big high-latitude countries
    # do not look larger than they are, as they would in Web Mercator.
    m = joined.to_crs(8857)
    norm = BoundaryNorm(BREAKS, len(COLOURS))
    fig, ax = plt.subplots(figsize=(11, 5.8), dpi=150)
    m.plot(ax=ax, color="#e7e7e7", edgecolor="white", lw=0.4)
    m[m["gco2_per_kwh"].notna()].plot(ax=ax, column="gco2_per_kwh", cmap=ListedColormap(COLOURS),
                                      norm=norm, edgecolor="white", lw=0.4)
    labels = ["Under 100", "100-250", "250-400", "400-550", "550 and over"]
    handles = [Patch(color=c, label=l) for c, l in zip(COLOURS, labels)]
    handles.append(Patch(color="#e7e7e7", label="No data"))
    ax.legend(handles=handles, title="gCO2e per kWh", loc="lower left", frameon=False, fontsize=8)
    ax.set_axis_off()
    ax.set_title("How carbon-intensive is each country's electricity?", loc="left", weight="bold")
    fig.text(0.02, 0.02, f"Latest year available, {newest - 3} to {newest}. Data: Ember, via Our World in "
             "Data or the Ember API. Boundaries: Natural Earth.", fontsize=8, color="#666666")
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(RESULTS / "07_carbon_intensity_map.png")

    joined[["iso_code", "name", "year", "gco2_per_kwh", "geometry"]].to_file(
        RESULTS / "07_carbon_intensity.gpkg", layer="carbon_intensity", driver="GPKG")
    print("\nSaved results/07_carbon_intensity_map.png and .gpkg")
    save(no_shape, "07_not_on_map.csv")
