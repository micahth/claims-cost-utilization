-- Q7: Next-year top-1% rate by chronic-condition count (2008 -> 2009).
-- A plain table to set beside the model: members are grouped by their 2008
-- condition count, and the 2009 top 1% is ranked across all members enrolled
-- in 2009, exactly as in 04a, before linking back to 2008.
-- Members not enrolled in 2009 (deaths or no coverage months) are reported in
-- their own column instead of being dropped, and the rate and lift use only
-- members enrolled in both years.
WITH ranked AS (
  SELECT yr, member_id,
         ROW_NUMBER() OVER (PARTITION BY yr ORDER BY paid_total DESC, member_id) <=
           CEIL(0.01 * COUNT(*) OVER (PARTITION BY yr)) AS is_top1
  FROM member_year
  WHERE part_a_months > 0 OR part_b_months > 0
),
base AS (
  SELECT member_id,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt
  FROM member_year
  WHERE yr = 2008 AND (part_a_months > 0 OR part_b_months > 0)
),
segments AS (
  SELECT
    CASE WHEN b.chronic_cnt >= 6 THEN '6+' ELSE CAST(b.chronic_cnt AS VARCHAR) END AS chronic_conditions,
    MIN(b.chronic_cnt)                     AS sort_order,
    COUNT(*)                               AS members_2008,
    COUNT(*) - COUNT(r.member_id)          AS not_enrolled_2009,
    COUNT(r.member_id)                     AS enrolled_2009,
    COUNT(*) FILTER (WHERE r.is_top1)      AS top1pct_2009
  FROM base b
  LEFT JOIN ranked r ON r.member_id = b.member_id AND r.yr = 2009
  GROUP BY 1
)
SELECT
  chronic_conditions, members_2008, not_enrolled_2009, enrolled_2009, top1pct_2009,
  ROUND(100.0 * top1pct_2009 / NULLIF(enrolled_2009, 0), 2) AS top1pct_2009_rate_pct,
  ROUND((top1pct_2009::DOUBLE / NULLIF(enrolled_2009, 0))
        / (SUM(top1pct_2009) OVER ()::DOUBLE / SUM(enrolled_2009) OVER ()), 2) AS lift
FROM segments
ORDER BY sort_order;
