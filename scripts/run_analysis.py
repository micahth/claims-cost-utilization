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
    text = path.read_text(encoding="utf-8")
    for stmt in re.split(r";\s*(?:\n|$)", text):
        body = stmt.strip()
        if body:
            yield body


def is_query(statement: str) -> bool:
    """Return whether a SQL statement begins with a result-producing query."""
    sql = re.sub(r"--.*", "", statement).strip()
    return bool(re.search(r"^\s*(WITH|SELECT)\b", sql, re.I))


def run_pipeline(con, sql_dir: Path = SQL_DIR, out_dir: Path = OUT_DIR) -> list[Path]:
    """Run SQL files in filename order and export every SELECT result to CSV."""
    out_dir.mkdir(exist_ok=True)
    exported = []
    for path in sorted(sql_dir.glob("*.sql")):
        print(f"\n=== {path.name} ===")
        n = 0
        for stmt in statements(path):
            if all(line.strip().startswith("--") or not line.strip() for line in stmt.splitlines()):
                continue
            rel = con.execute(stmt + ";")
            if not is_query(stmt):
                continue
            df = rel.fetchdf()
            n += 1
            label = re.search(r"^-- (\d\w)\.", stmt, re.M)
            name = f"{path.stem}_{label.group(1) if label else n}.csv"
            destination = out_dir / name
            df.to_csv(destination, index=False)
            exported.append(destination)
            print(f"\n[{name}]  ({len(df)} rows)")
            print(df.head(15).to_string(index=False))
    return exported


def main():
    con = duckdb.connect(str(ROOT / "claims.duckdb"))
    try:
        run_pipeline(con)
    finally:
        con.close()


if __name__ == "__main__":
    main()
