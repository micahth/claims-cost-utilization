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
    assert "scikit-learn==" in requirements
    assert (ROOT / ".github" / "workflows" / "ci.yml").is_file()
    assert (ROOT / "DATA_DICTIONARY.md").is_file()
