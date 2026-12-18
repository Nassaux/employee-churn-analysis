"""Runs every .sql file in this folder with DuckDB and saves each result as Markdown in sql/results/.
Usage (from the repo root): python sql/run_queries.py
"""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parent.parent
con = duckdb.connect()
con.execute(f"CREATE VIEW raw AS SELECT * FROM read_csv_auto('{ROOT / 'data/employee_turnover_data_15k.csv'}', all_varchar=true)")
con.execute(f"CREATE VIEW clean AS SELECT * FROM read_csv_auto('{ROOT / 'data/employee_turnover_clean.csv'}')")

out = Path(__file__).parent / "results"
out.mkdir(exist_ok=True)
for f in sorted(Path(__file__).parent.glob("*.sql")):
    statements = [s.strip() for s in f.read_text().split(";") if s.strip() and not all(
        l.strip().startswith("--") or not l.strip() for l in s.strip().splitlines())]
    parts = []
    for sql in statements:
        df = con.execute(sql).df()
        parts.append(df.to_markdown(index=False))
    (out / f"{f.stem}.md").write_text(f"# {f.stem}\n\n" + "\n\n".join(parts) + "\n")
    print(f"✓ {f.name}")
