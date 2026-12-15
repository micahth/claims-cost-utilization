"""Checks for PMPM denominators, persistence groups, stable claim keys, and model metrics."""
import csv
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from scripts.run_analysis import statements
from scripts.train_model import evaluate


ROOT = Path(__file__).resolve().parents[1]

MEMBER_YEAR = """
    CREATE TABLE member_year (
        yr INTEGER, member_id VARCHAR, death_dt DATE,
        part_a_months INTEGER, part_b_months INTEGER,
        paid_ip DOUBLE, paid_op DOUBLE, paid_carrier DOUBLE, paid_total DOUBLE,
        paid_part_a DOUBLE, paid_part_b DOUBLE
    )
"""


def add_member(con, yr, member_id, a, b, ip, op, car, death_dt=None):
    con.execute(
        "INSERT INTO member_year VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [yr, member_id, death_dt, a, b, ip, op, car, ip + op + car,
         ip if a > 0 else 0, op + car if b > 0 else 0],
    )


def test_pmpm_divides_each_piece_by_its_own_coverage_months():
    sql = list(statements(ROOT / "sql" / "02_pmpm_by_year_state.sql"))[0]
    con = duckdb.connect(":memory:")
    try:
        con.execute(MEMBER_YEAR)
        # Member 1 has Part A all year but Part B for only 6 months.
        add_member(con, 2008, "1", 12, 6, 1200, 300, 300)
        # Member 2 has both parts all year.
        add_member(con, 2008, "2", 12, 12, 0, 600, 600)
        row = con.execute(sql).fetchdf().iloc[0]
    finally:
        con.close()
    assert row["pmpm_part_a"] == 50.0   # 1,200 / 24 Part A months
    assert row["pmpm_part_b"] == 100.0  # 1,800 / 18 Part B months
    assert row["pmpm"] == 150.0
    # The old formula, all spend over Part A months, would give 125.
    assert row["pmpm_op"] + row["pmpm_carrier"] == row["pmpm_part_b"]


def test_persistence_keeps_members_who_die_or_leave():
    sql = list(statements(ROOT / "sql" / "04_high_cost_claimants.sql"))[1]
    con = duckdb.connect(":memory:")
    try:
        con.execute(MEMBER_YEAR)
        # 400 members a year puts 4 in the top 1%.
        for i in range(400):
            add_member(con, 2008, f"m{i:03}", 12, 12, 0, 0, 10)
            add_member(con, 2009, f"m{i:03}", 12, 12, 0, 0, 10)
        con.execute("DELETE FROM member_year WHERE member_id IN ('m000','m001','m002','m003')")
        add_member(con, 2008, "m000", 12, 12, 9000, 0, 0)  # stays top 1%
        add_member(con, 2009, "m000", 12, 12, 9000, 0, 0)
        add_member(con, 2008, "m001", 12, 12, 8000, 0, 0)  # falls below
        add_member(con, 2009, "m001", 12, 12, 0, 0, 0)
        add_member(con, 2008, "m002", 6, 6, 7000, 0, 0, death_dt="2008-06-01")  # dies
        add_member(con, 2008, "m003", 12, 12, 6000, 0, 0)  # alive, no 2009 coverage
        add_member(con, 2009, "m003", 0, 0, 0, 0, 0)
        row = con.execute(sql).fetchdf().iloc[0]
    finally:
        con.close()
    assert row["top1pct_members"] == 4
    assert (row["still_top1pct"], row["below_top1pct"], row["died"], row["not_enrolled_next_yr"]) == (1, 1, 1, 1)
    assert row["still_top1pct_pct"] == 25.0
    assert row["persistence_pct_enrolled"] == 50.0


def claim_keys(con, sql, csv_path):
    con.execute(sql.replace(
        "data/raw/DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv", str(csv_path)
    ))
    return con.execute(
        "SELECT claim_key, member_id, admit_dt, paid_amt FROM inpatient_claims ORDER BY claim_key"
    ).fetchall()


def test_claim_keys_do_not_depend_on_source_row_order(tmp_path):
    sql = next(s for s in statements(ROOT / "sql" / "01_load.sql")
               if "TABLE inpatient_claims" in s)
    header = ["DESYNPUF_ID", "CLM_ID", "SEGMENT", "CLM_FROM_DT", "CLM_THRU_DT", "PRVDR_NUM",
              "CLM_PMT_AMT", "CLM_ADMSN_DT", "NCH_BENE_DSCHRG_DT", "CLM_UTLZTN_DAY_CNT",
              "ICD9_DGNS_CD_1", "CLM_DRG_CD"]
    rows = [
        # Two claims that tie on every key column except diagnosis.
        ["B", "5.4E+14", "1", "20090105", "20090107", "P1", "500", "20090105", "20090107", "2", "486", "1"],
        ["B", "5.4E+14", "1", "20090105", "20090107", "P1", "500", "20090105", "20090107", "2", "4280", "1"],
        ["A", "5.4E+14", "1", "20080301", "20080305", "P2", "900", "20080301", "20080305", "4", "389", "2"],
        ["A", "5.4E+14", "1", "20080101", "20080102", "P2", "100", "20080101", "20080102", "1", "5990", "3"],
    ]
    forward, backward = tmp_path / "forward.csv", tmp_path / "backward.csv"
    for path, ordered in ((forward, rows), (backward, rows[::-1])):
        with path.open("w", newline="") as f:
            csv.writer(f).writerows([header, *ordered])
    con = duckdb.connect(":memory:")
    try:
        first = claim_keys(con, sql, forward)
        diagnoses_first = con.execute(
            "SELECT claim_key, primary_dx FROM inpatient_claims ORDER BY claim_key").fetchall()
        second = claim_keys(con, sql, backward)
        diagnoses_second = con.execute(
            "SELECT claim_key, primary_dx FROM inpatient_claims ORDER BY claim_key").fetchall()
    finally:
        con.close()
    assert first == second
    assert diagnoses_first == diagnoses_second
    assert [r[1] for r in first] == ["A", "A", "B", "B"]


def test_evaluate_reports_capture_at_one_percent():
    n = 200
    test = pd.DataFrame({
        "top1pct_next_year": [True, True] + [False] * (n - 2),
        "paid_total_next_year": [50_000.0, 40_000.0] + [100.0] * (n - 2),
    })
    score = np.zeros(n)
    score[0] = 1.0   # one true positive scored highest
    score[5] = 0.9   # one false positive scored second
    result = evaluate("toy", score, test)
    assert result["flagged_top1pct"] == 2
    assert result["precision_at_1pct"] == 0.5
    assert result["recall_at_1pct"] == 0.5
    assert result["next_yr_cost_share_flagged_pct"] == round(100 * 50_100 / (90_000 + 19_800), 1)


def test_checked_in_model_beats_prior_cost_baseline():
    with (ROOT / "output" / "07_high_cost_model_metrics.csv").open(newline="", encoding="utf-8") as f:
        rows = {r["model"]: r for r in csv.DictReader(f)}
    baseline = rows["Baseline: prior-year cost"]
    for model in ("Logistic regression", "Gradient boosting"):
        assert float(rows[model]["precision_at_1pct"]) > float(baseline["precision_at_1pct"])
        assert float(rows[model]["roc_auc"]) > float(baseline["roc_auc"])


FLAGS = ["has_alzheimers", "has_chf", "has_ckd", "has_cancer", "has_copd", "has_depression",
         "has_diabetes", "has_ihd", "has_osteoporosis", "has_ra_oa", "has_stroke_tia"]


def model_fixture():
    """Small member_year and claims tables, run through sql/07_model_features.sql."""
    from scripts.train_model import split

    con = duckdb.connect(":memory:")
    con.execute(f"""
        CREATE TABLE member_year (
            yr INTEGER, member_id VARCHAR, death_dt DATE,
            part_a_months INTEGER, part_b_months INTEGER,
            paid_ip DOUBLE, paid_op DOUBLE, paid_carrier DOUBLE, paid_total DOUBLE,
            has_esrd BOOLEAN, {", ".join(f"{f} BOOLEAN" for f in FLAGS)}
        )
    """)
    con.execute("CREATE TABLE inpatient_claims (member_id VARCHAR, admit_dt DATE, discharge_dt DATE)")
    con.execute("CREATE TABLE outpatient_claims (member_id VARCHAR, service_dt DATE)")

    def member(yr, member_id, cost=10.0, a=12, b=12, death_dt=None):
        con.execute(
            f"INSERT INTO member_year VALUES (?, ?, ?, ?, ?, ?, 0, 0, ?, false, {', '.join(['false'] * len(FLAGS))})",
            [yr, member_id, death_dt, a, b, cost, cost],
        )

    fillers = [f"f{i:03}" for i in range(150)]
    for yr in (2008, 2009, 2010):
        for m in fillers:
            member(yr, m)
    for m in ("t1", "t2", "t3"):           # tied at the top in 2009
        member(2008, m)
        member(2009, m, cost=1000.0)
        member(2010, m)
    member(2008, "d", death_dt="2008-06-01")  # dies in 2008, no 2009 row
    member(2008, "z")                          # alive, zero coverage months in 2009
    member(2009, "z", a=0, b=0)
    member(2008, "b")                          # Part B only in 2009: still enrolled
    member(2009, "b", a=0, b=12)
    member(2010, "b")
    member(2008, "s")                          # stay runs past December 31
    member(2009, "s")
    member(2010, "s")
    con.execute("INSERT INTO inpatient_claims VALUES ('s', DATE '2008-12-28', DATE '2009-01-03')")
    con.execute("INSERT INTO outpatient_claims VALUES ('s', DATE '2008-12-30'), ('s', DATE '2009-02-01')")

    sql = list(statements(ROOT / "sql" / "07_model_features.sql"))[0]
    con.execute(sql)
    return con, split


def test_model_label_breaks_ties_and_excludes_leavers():
    con, split = model_fixture()
    try:
        rows = con.execute("""
            SELECT member_id, top1pct_next_year, died_base_year
            FROM model_features WHERE base_year = 2008
        """).fetchdf().set_index("member_id")
        train, test, unlabeled = split(con)
    finally:
        con.close()
    # 155 members are enrolled in 2009, so the top 1% is 2 members.
    # t1, t2 and t3 tie on cost; member_id decides, so t3 misses out.
    assert rows.loc["t1", "top1pct_next_year"] and rows.loc["t2", "top1pct_next_year"]
    assert not rows.loc["t3", "top1pct_next_year"]
    # A Part-B-only year still counts as enrolled.
    assert rows.loc["b", "top1pct_next_year"] == False  # noqa: E712 (labeled, not NULL)
    # Death and zero coverage months both leave the label NULL.
    assert pd.isna(rows.loc["d", "top1pct_next_year"]) and rows.loc["d", "died_base_year"]
    assert pd.isna(rows.loc["z", "top1pct_next_year"]) and not rows.loc["z", "died_base_year"]
    # split() drops the leavers from training and returns them separately.
    assert set(unlabeled.query("base_year == 2008")["member_id"]) == {"d", "z"}
    assert not {"d", "z"} & set(train["member_id"])
    assert (train["base_year"] == 2008).all() and (test["base_year"] == 2009).all()
    assert train["top1pct_next_year"].sum() == 2
    # z was not enrolled in 2009, so it has no 2009-base row at all, and every
    # member enrolled in 2009 has a 2010 row to label from.
    assert "z" not in set(test["member_id"])
    assert unlabeled.query("base_year == 2009").empty


def test_inpatient_days_stop_at_year_end():
    con, _ = model_fixture()
    try:
        s = con.execute("""
            SELECT base_year, ip_stays, ip_days, op_claims
            FROM model_features WHERE member_id = 's' ORDER BY base_year
        """).fetchall()
    finally:
        con.close()
    # Admitted Dec 28, 2008, discharged Jan 3, 2009: 4 nights in 2008, 2 in 2009.
    # The stay counts once, in the year of admission.
    assert s == [(2008, 1, 4, 1), (2009, 0, 2, 1)]


def test_condition_table_keeps_a_row_when_one_side_is_empty():
    sql = list(statements(ROOT / "sql" / "06_chronic_vs_non_chronic.sql"))[3]
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"""
            CREATE TABLE member_year AS
            SELECT 2009 AS yr, CAST(i AS VARCHAR) AS member_id, 12 AS part_a_months,
                   12 AS part_b_months, 1200.0 * (i + 1) AS paid_part_a, 0.0 AS paid_part_b,
                   true AS has_ckd,      -- everybody has kidney disease
                   i = 0 AS has_copd,    -- one member has COPD
                   {", ".join(f"false AS {f}" for f in FLAGS if f not in ("has_ckd", "has_copd"))}
            FROM range(3) t(i)
        """)
        rows = {r[0]: r for r in con.execute(sql).fetchall()}
    finally:
        con.close()
    assert len(rows) == 11  # nothing dropped, including conditions nobody has
    # (cond, members_with, prevalence_pct, pmpm_with, pmpm_without, cost_multiple)
    assert rows["Chronic kidney"] == ("Chronic kidney", 3, 100.0, 200.0, None, None)
    assert rows["COPD"] == ("COPD", 1, 33.3, 100.0, 250.0, 0.4)
    assert rows["Cancer"] == ("Cancer", 0, 0.0, None, 200.0, None)
