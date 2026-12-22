# Electricity data demos

Eight small, runnable demos of an energy data analyst's work, from ingesting data to a published map.
They use real electricity data by country, 2000 to 2025.

| # | Demo | Question it answers |
|---|---|---|
| 1 | Get data | Can I bring data in from an API and record where it came from? |
| 2 | Validate | Is this dataset safe to publish? |
| 3 | Compare releases | What changed since the last version, and which fuel caused it? |
| 4 | Insight | Did clean power grow faster than demand? |
| 5 | Estimate missing | How do I fill late reporters, and how wrong could I be? |
| 6 | SQL | Can I answer the same kind of question in SQL? |
| 7 | Map | Where is electricity most carbon-intensive? |
| 8 | Check against official | Does the UK data agree with government statistics? |

## Run it on GitHub (nothing to install)

1. Open the **Actions** tab. If asked, enable workflows.
2. Choose **Run a demo**, then **Run workflow**.
3. Pick a demo, and pick `snapshot` or `api`.
4. Open the finished run. The output is on the page, and the files are under **Artifacts**.

### Add your API key

Needed only for `api`. A free key comes from [ember-energy.org/data/api](https://ember-energy.org/data/api).

**Settings > Secrets and variables > Actions > New repository secret**, name `EMBER_API_KEY`.
Never put the key in a file.

## Run it on Windows

```
cd "path\to\ember-demo-kit"
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python demos/run.py all
```

For the live API, first run `set EMBER_API_KEY=your-key` in the same Command Prompt window, then
`python demos/run.py 1 --source api`.

## Method notes

- **Countries only.** Regional rows such as World are flagged and left out of sums, to avoid double-counting.
- **Flag, don't fix.** Validation never changes a value. FAIL means impossible; REVIEW means unusual.
- **Estimates are labelled.** Demo 5 writes them to a separate file with `is_estimate` and the method used.
- **Estimates are tested.** Each method is scored on years where the answer is known, using earlier years only.
- **Demo 3 always uses the two saved releases**, whichever source you pick.

## Limits

- The saved data is Our World in Data's version. It combines Ember with the Energy Institute's Statistical
  Review, so a revision can come from either source, or from how they are combined.
- The API lists net imports as a series beside the fuels. It is trade, not generation, so it is stored
  separately and used only to check that demand = generation + net imports.
- The 1:110m boundaries leave out many small countries. Demo 7 lists them in `07_not_on_map.csv`.

## Sources

- Electricity data: Ember and the Energy Institute, processed by
  [Our World in Data](https://github.com/owid/energy-data) (CC BY 4.0). Releases of 17 July 2025 and
  27 April 2026, trimmed to 16 columns and to 2000 onwards.
- [Ember API](https://ember-energy.org/data/api) and
  [methodology](https://files.ember-energy.org/public-downloads/ember_electricity_data_methodology.pdf).
- UK official figures: Digest of UK Energy Statistics and related government articles, typed by hand from the
  documents linked in `data/snapshot/uk_official.csv` (Open Government Licence v3.0). Each year uses the edition that
  first reported it, so later revisions are not included.
- Boundaries: [Natural Earth](https://www.naturalearthdata.com/) (public domain).

Built with AI coding assistance. The checks in `tests/` run on every push.
