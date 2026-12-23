"""Prove that the checks catch errors. A check that never fails proves nothing."""
import importlib
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "demos"), str(ROOT / "practice")]
get_data = importlib.import_module("01_get_data")
validate = importlib.import_module("02_validate")
releases = importlib.import_module("03_compare_releases")
insight = importlib.import_module("04_insight")
official = importlib.import_module("08_check_against_official")
missing = importlib.import_module("05_estimate_missing")


@pytest.fixture(scope="module")
def real():
    return get_data.from_snapshot()


def count(summary, rule):
    return int(summary.set_index("rule").loc[rule, "exceptions"])


def test_real_data_breaks_no_fail_rule(real):
    summary, _ = validate.check(*real)
    assert summary.loc[summary["level"] == "FAIL", "exceptions"].sum() == 0


def test_planted_errors_are_caught(real):
    generation, totals = (t.copy() for t in real)
    row = generation.index[(generation["entity"] == "United Kingdom") & (generation["year"] == 2020)
                           & (generation["fuel"] == "Gas")][0]
    generation.loc[row, "twh"] *= -1                                          # sign error
    generation = pd.concat([generation, generation.loc[[row]]])               # duplicate
    totals.loc[(totals["entity"] == "France") & (totals["year"] == 2020), "demand_twh"] *= 1000   # unit error
    totals = totals[~((totals["entity"] == "Spain") & (totals["year"] == 2010))]                  # gap
    summary, _ = validate.check(generation, totals)
    assert count(summary, "Negative generation") == 2
    assert count(summary, "Duplicate rows") == 2
    assert count(summary, "Fuels do not sum to total") == 1
    assert count(summary, "Demand does not balance") == 1
    assert count(summary, "Gap in years") == 1


def test_world_growth_is_close_to_embers_published_figures(real):
    """Global Electricity Review 2026: demand 31,779 TWh, up 849; clean up 887."""
    w = insight.growth(*real, "World").set_index("year").loc[2025]
    assert w["demand_twh"] == pytest.approx(31779, rel=0.001)
    assert w["demand_change"] == pytest.approx(849, rel=0.01)
    assert w["clean_change"] == pytest.approx(887, rel=0.01)


def test_backtest_never_uses_the_answer():
    wide = pd.DataFrame({2019: [1.0], 2020: [2.0], 2021: [3.0], 2022: [4.0], 2023: [99.0]},
                        index=pd.MultiIndex.from_tuples([("A", "Gas")], names=["entity", "fuel"]))
    scores = missing.backtest(wide, [2023])
    assert scores.loc["carry forward", "abs_error"] == 95


def test_small_revisions_are_ignored():
    old = pd.DataFrame({"entity": ["A", "B"], "year": [2024, 2024], "generation_twh": [100.0, 100.0]})
    new = old.assign(generation_twh=[100.5, 110.0])
    assert releases.compare(old, new)[1]["entity"].tolist() == ["B"]


def test_repeated_value_is_flagged(real):
    generation, totals = real[0].copy(), real[1]
    uk_gas = (generation["entity"] == "United Kingdom") & (generation["fuel"] == "Gas")
    value_2019 = generation.loc[uk_gas & (generation["year"] == 2019), "twh"].iloc[0]
    generation.loc[uk_gas & (generation["year"] == 2020), "twh"] = value_2019
    before, _ = validate.check(*real)
    after, _ = validate.check(generation, totals)
    rule = "Same value as last year"
    assert count(after, rule) == count(before, rule) + 1


def test_blank_fuel_is_not_treated_as_zero():
    """A fuel missing from the old release must not look like a huge increase."""
    old = pd.DataFrame({"entity": "A", "year": 2024, "fuel": ["Hydro"], "twh": [5.0]})
    new = pd.DataFrame({"entity": "A", "year": 2024, "fuel": ["Hydro", "Gas"], "twh": [6.0, 80.0]})
    rows = pd.DataFrame({"entity": ["A"], "year": [2024], "change_twh": [-20.0]})
    out = releases.main_fuel(old, new, rows).iloc[0]
    assert pd.isna(out["fuel"]) and out["note"] == "fuel detail missing in one release"


def uk_official():
    return pd.read_csv(ROOT / "data" / "snapshot" / "uk_official.csv")


def test_saved_uk_data_agrees_with_government_figures(real):
    m = official.compare(real[1], uk_official())
    assert "DIFFERS" not in set(m["result"])


def test_wrong_imports_pass_demo_2_but_not_demo_8(real):
    """The reason demo 8 exists: data can agree with itself and still be wrong."""
    generation, totals = real[0], real[1].copy()
    row = (totals["entity"] == "United Kingdom") & (totals["year"] == 2024)
    totals.loc[row, ["net_imports_twh", "demand_twh"]] -= 10
    summary, _ = validate.check(generation, totals)
    assert count(summary, "Demand does not balance") == 0
    m = official.compare(totals, uk_official())
    assert set(m[m["result"] == "DIFFERS"]["measure"]) == {"net_imports_twh", "demand_twh"}
    assert "comes from net imports" in official.conclusion(m)


# --- Ember API, using fake replies shaped like its published specification ---

class Reply:
    def __init__(self, rows, status=200, claimed=None):
        self.status_code, self.rows = status, rows
        self.claimed = len(rows) if claimed is None else claimed

    def json(self):
        return {"stats": {"number_of_records": self.claimed}, "data": self.rows}


def fake_api(url, params, timeout):
    base = {"entity": "United Kingdom", "entity_code": "GBR", "is_aggregate_entity": False,
            "date": params["start_date"]}
    if "generation" in url:
        def g(name, twh, agg=False):
            return {**base, "series": name, "is_aggregate_series": agg, "generation_twh": twh,
                    "share_of_generation_pct": 0}
        return Reply([g("Gas", 60.0), g("Wind", 40.0), g("Clean", 40.0, True),
                      g("Total generation", 100.0, True), g("Net imports", 10.0)])
    if "demand" in url:
        return Reply([{**base, "demand_twh": 110.0, "demand_kwh_per_capita": 1}])
    return Reply([{**base, "emissions_intensity_gco2_per_kwh": 250.0}])


def test_api_route_gives_the_same_tables(monkeypatch, tmp_path, real):
    monkeypatch.setattr(get_data.requests, "get", fake_api)
    monkeypatch.setattr(get_data, "RAW", tmp_path)
    generation, totals = get_data.from_api("fake", 2023, 2024)
    assert set(generation.columns) == set(real[0].columns)
    assert set(totals.columns) == set(real[1].columns)
    assert sorted(generation["fuel"].unique()) == ["Gas", "Wind"]     # aggregates dropped
    assert totals["generation_twh"].tolist() == [100.0, 100.0]
    assert totals["net_imports_twh"].tolist() == [10.0, 10.0]         # kept, but not as a fuel
    summary, _ = validate.check(generation, totals)
    assert summary.loc[summary["level"] == "FAIL", "exceptions"].sum() == 0


def test_unknown_series_stops_the_run(monkeypatch, tmp_path):
    def surprise(url, params, timeout):
        reply = fake_api(url, params, timeout)
        if "generation" in url:
            reply.rows[0]["series"] = "Fusion"
        return reply
    monkeypatch.setattr(get_data.requests, "get", surprise)
    monkeypatch.setattr(get_data, "RAW", tmp_path)
    with pytest.raises(SystemExit, match="Fusion"):
        get_data.from_api("fake", 2024, 2024)


def test_missing_rows_stop_the_run(monkeypatch):
    monkeypatch.setattr(get_data.requests, "get", lambda *a, **k: Reply([{}], claimed=5))
    with pytest.raises(SystemExit, match="reports 5 rows"):
        get_data.call_api("electricity-demand", "fake", 2024, 2024)


def test_error_message_never_shows_the_key(monkeypatch):
    monkeypatch.setattr(get_data.requests, "get", lambda *a, **k: Reply([], status=403))
    with pytest.raises(SystemExit) as stopped:
        get_data.call_api("electricity-demand", "SECRET123", 2024, 2024)
    assert "SECRET123" not in str(stopped.value)


def test_practice_solution_recovers_the_true_figures():
    solution = importlib.import_module("solution")
    table, _, _ = solution.solve()
    truth, _ = get_data.from_snapshot()
    m = table.merge(truth, left_on=["country", "year", "fuel"], right_on=["entity", "year", "fuel"])
    assert len(m) == 144
    assert (m["twh_x"] - m["twh_y"]).abs().max() < 0.02
