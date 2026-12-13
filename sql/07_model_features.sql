-- Q6: Feature table for predicting next year's top-1% members.
-- One row per member per base year N (2008, 2009) for members enrolled in N
-- (any Part A or B months). Features describe year N; the label says whether
-- the member is in the top 1% of year N+1, ranked exactly as in 04a.
-- Members with no enrolled row in N+1 (deaths, or no coverage months that
-- year) get a NULL label; scripts/train_model.py counts them and leaves them
-- out of training. Race and sex are not used as features.
-- Inpatient days count only nights that fall inside year N, so a stay that
-- runs past December 31 does not leak N+1 utilization into year-N features.

CREATE OR REPLACE TABLE model_features AS
WITH enrolled AS (
  SELECT * FROM member_year WHERE part_a_months > 0 OR part_b_months > 0
),
ranked AS (
  SELECT yr, member_id,
         ROW_NUMBER() OVER (PARTITION BY yr ORDER BY paid_total DESC, member_id) <=
           CEIL(0.01 * COUNT(*) OVER (PARTITION BY yr)) AS is_top1,
         paid_total
  FROM enrolled
),
years AS (
  SELECT DISTINCT yr, MAKE_DATE(yr, 1, 1) AS yr_start, MAKE_DATE(yr + 1, 1, 1) AS next_start
  FROM member_year
),
ip AS (
  -- Stays are counted in the year they were admitted; nights in the years
  -- they overlap. A discharge before admission counts as zero nights.
  SELECT c.member_id, y.yr,
         COUNT(*) FILTER (WHERE c.admit_dt >= y.yr_start)                  AS ip_stays,
         SUM(GREATEST(DATE_DIFF('day', GREATEST(c.admit_dt, y.yr_start),
                                       LEAST(COALESCE(c.discharge_dt, c.admit_dt), y.next_start)), 0))
                                                                            AS ip_days
  FROM inpatient_claims c
  JOIN years y
    ON c.admit_dt < y.next_start
   AND COALESCE(c.discharge_dt, c.admit_dt) >= y.yr_start
  GROUP BY ALL
),
op AS (
  SELECT member_id, YEAR(service_dt) AS yr, COUNT(*) AS op_claims
  FROM outpatient_claims
  GROUP BY ALL
)
SELECT
  e.yr                                   AS base_year,
  e.member_id,
  e.part_a_months, e.part_b_months,
  e.paid_ip, e.paid_op, e.paid_carrier, e.paid_total,
  e.has_esrd,
  e.has_alzheimers, e.has_chf, e.has_ckd, e.has_cancer, e.has_copd,
  e.has_depression, e.has_diabetes, e.has_ihd, e.has_osteoporosis,
  e.has_ra_oa, e.has_stroke_tia,
  (e.has_alzheimers::INT + e.has_chf::INT + e.has_ckd::INT + e.has_cancer::INT
   + e.has_copd::INT + e.has_depression::INT + e.has_diabetes::INT + e.has_ihd::INT
   + e.has_osteoporosis::INT + e.has_ra_oa::INT + e.has_stroke_tia::INT) AS chronic_cnt,
  COALESCE(ip.ip_stays, 0)               AS ip_stays,
  COALESCE(ip.ip_days, 0)                AS ip_days,
  COALESCE(op.op_claims, 0)              AS op_claims,
  COALESCE(YEAR(e.death_dt) = e.yr, FALSE) AS died_base_year,  -- not a feature
  r0.is_top1                             AS top1pct_base_year,
  r1.is_top1                             AS top1pct_next_year,   -- label; NULL if not enrolled in N+1
  r1.paid_total                          AS paid_total_next_year
FROM enrolled e
JOIN ranked r0     ON r0.member_id = e.member_id AND r0.yr = e.yr
LEFT JOIN ranked r1 ON r1.member_id = e.member_id AND r1.yr = e.yr + 1
LEFT JOIN ip       ON ip.member_id = e.member_id AND ip.yr = e.yr
LEFT JOIN op       ON op.member_id = e.member_id AND op.yr = e.yr
WHERE e.yr < (SELECT MAX(yr) FROM member_year);
