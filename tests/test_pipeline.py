from pathlib import Path

import duckdb

from scripts.run_analysis import is_query, run_pipeline, statements


ROOT = Path(__file__).resolve().parents[1]


def test_statements_split_sql_without_losing_comment_title(tmp_path):
    sql = tmp_path / "example.sql"
    sql.write_text("-- 1a. Example\nSELECT 1;\n\n-- 1b. Another\nSELECT 2;", encoding="utf-8")

    parsed = list(statements(sql))

    assert parsed == [
        "-- 1a. Example\nSELECT 1",
        "-- 1b. Another\nSELECT 2",
    ]


def test_is_query_recognizes_common_result_statements():
    assert is_query("WITH data AS (SELECT 1) SELECT * FROM data")
    assert is_query("-- title\nSELECT 1")
    assert not is_query("CREATE TABLE example (id INTEGER)")


def test_pipeline_exports_select_results(tmp_path):
    sql_dir = tmp_path / "sql"
    sql_dir.mkdir()
    (sql_dir / "01_example.sql").write_text(
        "-- 1a. Numbers\nSELECT 1 AS value UNION ALL SELECT 2;",
        encoding="utf-8",
    )
    out_dir = tmp_path / "output"
    con = duckdb.connect(":memory:")
    try:
        exported = run_pipeline(con, sql_dir, out_dir)
    finally:
        con.close()

    assert exported == [out_dir / "01_example_1a.csv"]
    assert (out_dir / "01_example_1a.csv").read_text(encoding="utf-8") == "value\n1\n2\n"


def test_project_has_dependency_and_documentation_files():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "duckdb==1.4.1" in requirements
    assert (ROOT / ".github" / "workflows" / "ci.yml").is_file()
    assert (ROOT / "DATA_DICTIONARY.md").is_file()


def test_next_year_segments_and_chronic_chart_use_complete_years():
    con = duckdb.connect(":memory:")
    flags = [
        "has_alzheimers", "has_chf", "has_ckd", "has_cancer", "has_copd",
        "has_depression", "has_diabetes", "has_ihd", "has_osteoporosis",
        "has_ra_oa", "has_stroke_tia",
    ]
    flag_columns = ", ".join(
        f"(id = 0 AND {i} < 6) AS {flag}" for i, flag in enumerate(flags)
    )
    con.execute(f"""
        CREATE TABLE member_year AS
        SELECT yr, CAST(id AS VARCHAR) AS member_id,
          CASE WHEN yr = 2008 AND id = 2 THEN 0 ELSE 10 END AS member_months,
          CASE WHEN id = 0 THEN 1000 ELSE 100 END AS paid_total,
          {flag_columns}
        FROM (
          SELECT 2009 AS yr, range AS id FROM range(100)
          UNION ALL SELECT 2008, range FROM range(3)
          UNION ALL SELECT 2008, 101
          UNION ALL SELECT 2010, 0
        )
    """)
    try:
        segment_sql = (ROOT / "sql" / "07_next_year_segmentation.sql").read_text()
        segments = con.execute(segment_sql).fetchall()
        assert segments == [("0", 1, 0, 0.0, 0.0), ("6+", 1, 1, 100.0, 2.0)]

        chronic_sql = list(statements(ROOT / "sql" / "06_chronic_vs_non_chronic.sql"))[2]
        rows = con.execute(chronic_sql).fetchall()
        assert rows == [("0", 99, 100.0, 10.0), ("6+", 1, 1000.0, 100.0)]
    finally:
        con.close()


def test_readmission_windows_normalize_for_unequal_lengths():
    con = duckdb.connect(":memory:")
    con.execute("""
        CREATE TABLE inpatient_claims AS
        SELECT * FROM (VALUES
          (1, 'a', DATE '2009-01-01', DATE '2009-01-02', 100),
          (2, 'a', DATE '2009-01-03', DATE '2009-01-04', 200),
          (3, 'b', DATE '2009-01-01', DATE '2009-01-02', 100),
          (4, 'b', DATE '2009-02-01', DATE '2009-02-02', 300)
        ) AS t(claim_key, member_id, admit_dt, discharge_dt, paid_amt)
    """)
    try:
        timing_sql = list(statements(ROOT / "sql" / "05_readmissions.sql"))[2]
        assert con.execute(timing_sql).fetchall() == [
            ("1-7 days", 1, 7, 1, 0.1, 200.0, 200),
            ("22-30 days", 30, 9, 1, 0.1, 300.0, 300),
        ]
    finally:
        con.close()
