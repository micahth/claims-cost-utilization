"""Run the SQL pipeline in DuckDB and export every result set to output/*.csv.

Usage: python scripts/run_analysis.py
"""
import re
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "sql"
OUT_DIR = ROOT / "output"
OUT_DIR.mkdir(exist_ok=True)


def statements(path: Path):
    """Split a .sql file on semicolons, keeping any leading comment as a title."""
    for stmt in path.read_text().split(";\n"):
        body = stmt.strip()
        if body:
            yield body


def main():
    con = duckdb.connect(str(ROOT / "claims.duckdb"))
    for path in sorted(SQL_DIR.glob("*.sql")):
        print(f"\n=== {path.name} ===")
        n = 0
        for stmt in statements(path):
            # Drop pure-comment fragments
            if all(l.strip().startswith("--") or not l.strip() for l in stmt.splitlines()):
                continue
            rel = con.execute(stmt + ";")
            if not re.search(r"^\s*(WITH|SELECT)\b", re.sub(r"--.*", "", stmt).strip(), re.I):
                continue  # DDL: nothing to export
            df = rel.fetchdf()
            n += 1
            label = re.search(r"^-- (\d\w)\.", stmt, re.M)
            name = f"{path.stem}_{label.group(1) if label else n}.csv"
            df.to_csv(OUT_DIR / name, index=False)
            print(f"\n[{name}]  ({len(df)} rows)")
            print(df.head(15).to_string(index=False))
    con.close()


if __name__ == "__main__":
    main()
