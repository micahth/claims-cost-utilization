import csv
from pathlib import Path

import duckdb

from scripts.build_dashboard import build
from scripts.run_analysis import statements


ROOT = Path(__file__).resolve().parents[1]


def test_readmission_window_rates_use_actual_window_lengths():
    sql = list(statements(ROOT / "sql" / "05_readmissions.sql"))[2]
    con = duckdb.connect(":memory:")
    try:
        con.execute("""
            CREATE TABLE inpatient_claims (
                claim_key INTEGER, member_id VARCHAR, discharge_dt DATE,
                admit_dt DATE, paid_amt DOUBLE
            )
        """)
        for i, days in enumerate((1, 8, 15, 22, 30)):
            con.execute(
                """INSERT INTO inpatient_claims VALUES
                   (?, ?, DATE '2009-01-01', DATE '2008-12-30', 0),
                   (?, ?, NULL, DATE '2009-01-01' + ?::INTEGER, 100)""",
                [i * 2, str(i), i * 2 + 1, str(i), days],
            )
        rows = con.execute(sql).fetchall()
    finally:
        con.close()
    assert [(r[0], r[1], r[2]) for r in rows] == [
        ("1-7 days", 1, 0.1),
        ("8-14 days", 1, 0.1),
        ("15-21 days", 1, 0.1),
        ("22-30 days", 2, 0.2),
    ]


def test_dashboard_is_current_and_reports_full_labels():
    dashboard = build()
    assert (ROOT / "dashboard.html").read_text(encoding="utf-8") == dashboard
    with (ROOT / "output" / "03_top_diagnoses_1.csv").open(newline="", encoding="utf-8") as file:
        diagnoses = list(csv.DictReader(file))
    for row in diagnoses:
        assert row["description"] in dashboard
    positions = [dashboard.index(row["description"]) for row in diagnoses]
    assert positions == sorted(positions)
    assert "$382.76" in dashboard and "10.2%" in dashboard and "13.7%" in dashboard
    assert "PMPM rose 5% from 2008 to 2009" in dashboard
    assert "per Part B month" in dashboard
    assert "279.3" in dashboard and "183.0" in dashboard
    assert "2010 only, partial" in dashboard
