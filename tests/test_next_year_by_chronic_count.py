"""Checks for sql/08_next_year_by_chronic_count.sql."""
from pathlib import Path

import duckdb

from scripts.run_analysis import statements


ROOT = Path(__file__).resolve().parents[1]
FLAGS = ["has_alzheimers", "has_chf", "has_ckd", "has_cancer", "has_copd", "has_depression",
         "has_diabetes", "has_ihd", "has_osteoporosis", "has_ra_oa", "has_stroke_tia"]


def test_counts_leavers_and_ranks_next_year_before_linking():
    con = duckdb.connect(":memory:")
    try:
        con.execute(f"""
            CREATE TABLE member_year (
                yr INTEGER, member_id VARCHAR, part_a_months INTEGER,
                part_b_months INTEGER, paid_total DOUBLE,
                {", ".join(f"{f} BOOLEAN" for f in FLAGS)}
            )
        """)

        def member(yr, member_id, cost=10.0, conditions=0, a=12, b=12):
            flags = [i < conditions for i in range(len(FLAGS))]
            con.execute(f"INSERT INTO member_year VALUES (?, ?, ?, ?, ?, {', '.join('?' * len(FLAGS))})",
                        [yr, member_id, a, b, cost, *flags])

        # 150 healthy members in both years, plus one 2009-only member who
        # outspends everyone: the 2009 top 1% (2 of 153) is ranked across all
        # 2009 members, so "new" takes a slot even though it has no 2008 row.
        for i in range(150):
            member(2008, f"f{i:03}")
            member(2009, f"f{i:03}")
        member(2009, "new", cost=5000.0)
        member(2008, "sick", conditions=7)
        member(2009, "sick", cost=1000.0)
        member(2008, "sick2", conditions=6)
        member(2009, "sick2", cost=20.0)
        member(2008, "gone", conditions=6)            # no 2009 row
        member(2008, "zero", conditions=0)            # 2009 row, no coverage
        member(2009, "zero", a=0, b=0)
        rows = {r[0]: r for r in con.execute(
            list(statements(ROOT / "sql" / "08_next_year_by_chronic_count.sql"))[0]).fetchall()}
    finally:
        con.close()
    # (conditions, members_2008, not_enrolled_2009, enrolled_2009, top1pct_2009, rate, lift)
    assert rows["6+"][:6] == ("6+", 3, 1, 2, 1, 50.0)
    assert rows["0"][:6] == ("0", 151, 1, 150, 0, 0.0)
    # Overall linked rate is 1 of 152, so lift for 6+ is 0.5 / (1/152) = 76.
    assert rows["6+"][6] == 76.0
