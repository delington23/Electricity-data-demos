"""Demo 6 - The same questions in SQL.

Nice-to-have: SQL or cloud data tools such as BigQuery.

DuckDB runs SQL on CSV files with no server. The window functions here also
work in PostgreSQL and BigQuery.
"""
import duckdb

from common import CLEAN, heading, load, save

QUERIES = {
    "Top 10 countries by solar growth, latest year": """
        WITH solar AS (
            SELECT entity, year, twh,
                   LAG(twh)  OVER (PARTITION BY entity ORDER BY year) AS before,
                   LAG(year) OVER (PARTITION BY entity ORDER BY year) AS year_before
            FROM generation
            WHERE fuel = 'Solar' AND NOT is_aggregate
        )
        SELECT entity, year, ROUND(before, 1) AS before_twh, ROUND(twh, 1) AS twh,
               ROUND(twh - before, 1) AS growth_twh
        FROM solar
        WHERE year = (SELECT MAX(year) FROM solar) AND year_before = year - 1
        ORDER BY twh - before DESC
        LIMIT 10""",
    "Duplicate check (should return no rows)": """
        SELECT entity, year, fuel, COUNT(*) AS copies
        FROM generation
        GROUP BY entity, year, fuel
        HAVING COUNT(*) > 1""",
    "Countries that burned coal in 2015 and reported under 0.1 TWh in the latest year": """
        WITH latest AS (SELECT MAX(year) AS y FROM generation)
        SELECT a.entity, ROUND(a.twh, 2) AS coal_2015_twh, ROUND(b.twh, 2) AS coal_latest_twh
        FROM generation a
        JOIN generation b ON a.entity = b.entity AND a.fuel = b.fuel
        WHERE a.fuel = 'Coal' AND NOT a.is_aggregate AND a.year = 2015 AND a.twh > 0.5
          AND b.year = (SELECT y FROM latest) AND b.twh < 0.1
        ORDER BY a.twh DESC""",
}


def connect():
    db = duckdb.connect()
    db.execute("CREATE TABLE generation AS SELECT * FROM read_csv_auto(?)",
               [str(CLEAN / "generation.csv")])
    return db


if __name__ == "__main__":
    load("generation")          # gives a clear message if demo 01 has not been run
    db = connect()
    for number, (title, sql) in enumerate(QUERIES.items(), 1):
        heading(title)
        answer = db.execute(sql).df()
        print(answer.to_string(index=False) if len(answer) else "No rows")
        save(answer, f"06_query_{number}.csv")
