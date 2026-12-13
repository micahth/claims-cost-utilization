-- Q3: High-cost claimants: top 1% of members and their share of total cost.
-- Cost = Medicare paid (IP + OP + carrier) from the beneficiary summary file.
-- Members are ranked within a year by paid_total; member_id breaks ties so
-- the top 1% is the same on every run. Population: any Part A or B months.

-- 4a. Top 1% by year: share of spend, threshold, and profile.
WITH ranked AS (
  SELECT
    yr, member_id, paid_total, paid_ip,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt,
    ROW_NUMBER() OVER (PARTITION BY yr ORDER BY paid_total DESC, member_id) AS rn,
    COUNT(*)     OVER (PARTITION BY yr)                                     AS n
  FROM member_year
  WHERE part_a_months > 0 OR part_b_months > 0
)
SELECT
  yr,
  MAX(n)                                                              AS members,
  COUNT(*) FILTER (WHERE rn <= CEIL(0.01 * n))                        AS top1pct_members,
  ROUND(MIN(paid_total) FILTER (WHERE rn <= CEIL(0.01 * n)), 0)       AS top1pct_threshold,
  ROUND(SUM(paid_total) FILTER (WHERE rn <= CEIL(0.01 * n)), 0)       AS top1pct_paid,
  ROUND(SUM(paid_total), 0)                                           AS all_paid,
  ROUND(100.0 * SUM(paid_total) FILTER (WHERE rn <= CEIL(0.01 * n)) / SUM(paid_total), 1) AS top1pct_share_pct,
  ROUND(100.0 * SUM(paid_total) FILTER (WHERE rn <= CEIL(0.05 * n)) / SUM(paid_total), 1) AS top5pct_share_pct,
  ROUND(100.0 * SUM(paid_total) FILTER (WHERE rn <= CEIL(0.10 * n)) / SUM(paid_total), 1) AS top10pct_share_pct,
  ROUND(AVG(paid_total) FILTER (WHERE rn <= CEIL(0.01 * n)), 0)       AS avg_cost_top1pct,
  ROUND(AVG(paid_total) FILTER (WHERE rn >  CEIL(0.01 * n)), 0)       AS avg_cost_rest,
  ROUND(AVG(chronic_cnt) FILTER (WHERE rn <= CEIL(0.01 * n)), 2)      AS avg_chronic_top1pct,
  ROUND(AVG(chronic_cnt) FILTER (WHERE rn >  CEIL(0.01 * n)), 2)      AS avg_chronic_rest,
  ROUND(100.0 * SUM(paid_ip) FILTER (WHERE rn <= CEIL(0.01 * n))
        / SUM(paid_total) FILTER (WHERE rn <= CEIL(0.01 * n)), 1)     AS ip_pct_of_top1pct_cost
FROM ranked
GROUP BY yr
ORDER BY yr;

-- 4b. Persistence: of members in the top 1% in year N, where are they in N+1?
-- Every top-1% member lands in exactly one group:
--   still_top1pct      : enrolled in N+1 and again in the top 1%
--   below_top1pct      : enrolled in N+1 but no longer in the top 1%
--   died               : death date in year N (absent from the N+1 file)
--   not_enrolled_next_yr: alive but no N+1 row with Part A or B months
-- A left join keeps members who die or leave in the denominator instead of
-- silently dropping them. persistence_pct_enrolled is the old measure,
-- restricted to members still enrolled in N+1.
WITH ranked AS (
  SELECT yr, member_id,
         ROW_NUMBER() OVER (PARTITION BY yr ORDER BY paid_total DESC, member_id) <=
           CEIL(0.01 * COUNT(*) OVER (PARTITION BY yr)) AS is_top1
  FROM member_year
  WHERE part_a_months > 0 OR part_b_months > 0
),
outcomes AS (
  SELECT
    a.yr AS base_year,
    CASE WHEN b.is_top1                       THEN 'still_top1pct'
         WHEN b.member_id IS NOT NULL         THEN 'below_top1pct'
         WHEN YEAR(m.death_dt) <= a.yr        THEN 'died'
         ELSE 'not_enrolled_next_yr' END      AS outcome
  FROM ranked a
  JOIN member_year m ON m.member_id = a.member_id AND m.yr = a.yr
  LEFT JOIN ranked b ON b.member_id = a.member_id AND b.yr = a.yr + 1
  WHERE a.is_top1
    AND a.yr < (SELECT MAX(yr) FROM member_year)
)
SELECT
  base_year,
  COUNT(*)                                                    AS top1pct_members,
  COUNT(*) FILTER (WHERE outcome = 'still_top1pct')           AS still_top1pct,
  COUNT(*) FILTER (WHERE outcome = 'below_top1pct')           AS below_top1pct,
  COUNT(*) FILTER (WHERE outcome = 'died')                    AS died,
  COUNT(*) FILTER (WHERE outcome = 'not_enrolled_next_yr')    AS not_enrolled_next_yr,
  ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'still_top1pct') / COUNT(*), 1) AS still_top1pct_pct,
  ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'died') / COUNT(*), 1)          AS died_pct,
  ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'not_enrolled_next_yr') / COUNT(*), 1) AS not_enrolled_pct,
  ROUND(100.0 * COUNT(*) FILTER (WHERE outcome = 'still_top1pct')
        / NULLIF(COUNT(*) FILTER (WHERE outcome IN ('still_top1pct', 'below_top1pct')), 0), 1)
                                                              AS persistence_pct_enrolled
FROM outcomes
GROUP BY base_year
ORDER BY base_year;
