-- 7a. Illustrative risk segmentation: 2008 chronic-condition count versus
-- 2009 top-1% spending. Both years require positive Part A coverage months.
-- Rank the entire eligible 2009 population before linking to 2008, so the
-- outcome is the same national top-1% definition used in query 4a.
WITH next_year AS (
  SELECT member_id,
    ROW_NUMBER() OVER (ORDER BY paid_total DESC, member_id) <=
      CEIL(0.01 * COUNT(*) OVER ()) AS is_top1
  FROM member_year
  WHERE yr = 2009 AND member_months > 0
),
linked AS (
  SELECT
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt,
    n.is_top1
  FROM member_year m
  JOIN next_year n ON n.member_id = m.member_id
  WHERE m.yr = 2008 AND m.member_months > 0
),
segments AS (
  SELECT CASE WHEN chronic_cnt >= 6 THEN '6+' ELSE CAST(chronic_cnt AS VARCHAR) END AS chronic_conditions,
    MIN(chronic_cnt) AS sort_order,
    COUNT(*) AS members,
    COUNT(*) FILTER (WHERE is_top1) AS next_year_top1_members
  FROM linked
  GROUP BY 1
)
SELECT chronic_conditions, members, next_year_top1_members,
  ROUND(100.0 * next_year_top1_members / members, 2) AS next_year_top1_rate_pct,
  ROUND((next_year_top1_members::DOUBLE / members) /
    NULLIF(SUM(next_year_top1_members) OVER ()::DOUBLE / SUM(members) OVER (), 0), 2) AS lift_vs_linked_population
FROM segments
ORDER BY sort_order;
