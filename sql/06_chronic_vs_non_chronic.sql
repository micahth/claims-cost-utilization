-- Q5: Members with chronic conditions vs. without: cost comparison.
-- Chronic = at least one of the 11 CMS chronic-condition flags in that year.
-- Cost metrics are per member-year and PMPM (ratio of sums).
-- PMPM = inpatient paid / Part A months + (outpatient + carrier) / Part B months,
-- as in 02_pmpm_by_year_state.sql. Population: any Part A or B months.

WITH flagged AS (
  SELECT *,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt
  FROM member_year
  WHERE part_a_months > 0 OR part_b_months > 0
)
-- 6a. Chronic vs. non-chronic, by year and overall
SELECT
  COALESCE(CAST(yr AS VARCHAR), 'ALL')                         AS yr,
  CASE WHEN chronic_cnt > 0 THEN 'Chronic' ELSE 'No chronic' END AS cohort,
  COUNT(*)                                                     AS members,
  ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY yr), 1) AS pct_of_members,
  ROUND(AVG(paid_total), 0)                                    AS avg_paid_per_member,
  ROUND(MEDIAN(paid_total), 0)                                 AS median_paid_per_member,
  ROUND(SUM(paid_part_a) / SUM(part_a_months)
        + SUM(paid_part_b) / SUM(part_b_months), 2)            AS pmpm,
  ROUND(100.0 * SUM(paid_total) / SUM(SUM(paid_total)) OVER (PARTITION BY yr), 1) AS pct_of_total_cost
FROM flagged
GROUP BY ROLLUP (yr), (chronic_cnt > 0)
HAVING (chronic_cnt > 0) IS NOT NULL
ORDER BY yr, cohort DESC;

-- 6b. Cost multiple vs. no-chronic cohort, by year
WITH flagged AS (
  SELECT yr, part_a_months, part_b_months, paid_part_a, paid_part_b, paid_op, paid_carrier,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) > 0 AS is_chronic
  FROM member_year WHERE part_a_months > 0 OR part_b_months > 0
),
pm AS (
  SELECT yr, is_chronic,
         SUM(paid_part_a) / SUM(part_a_months)
           + SUM(paid_part_b) / SUM(part_b_months)                       AS pmpm,
         SUM(paid_part_a) / SUM(part_a_months)                           AS pmpm_ip,
         SUM(paid_op) FILTER (WHERE part_b_months > 0) / SUM(part_b_months)      AS pmpm_op,
         SUM(paid_carrier) FILTER (WHERE part_b_months > 0) / SUM(part_b_months) AS pmpm_car
  FROM flagged GROUP BY yr, is_chronic
)
SELECT
  c.yr,
  ROUND(c.pmpm, 2)                 AS chronic_pmpm,
  ROUND(n.pmpm, 2)                 AS non_chronic_pmpm,
  ROUND(c.pmpm / n.pmpm, 2)        AS cost_multiple,
  ROUND(c.pmpm_ip  / n.pmpm_ip, 2) AS ip_multiple,
  ROUND(c.pmpm_op  / n.pmpm_op, 2) AS op_multiple,
  ROUND(c.pmpm_car / n.pmpm_car, 2) AS carrier_multiple
FROM pm c JOIN pm n ON n.yr = c.yr AND NOT n.is_chronic
WHERE c.is_chronic
ORDER BY c.yr;

-- 6c. Dose-response: cost by number of chronic conditions (2009).
-- 2009 is the last complete year; partial 2010 has fewer claims, so fewer
-- conditions get flagged and costs run low.
SELECT
  CASE WHEN chronic_cnt >= 6 THEN '6+' ELSE CAST(chronic_cnt AS VARCHAR) END AS chronic_conditions,
  COUNT(*)                                        AS members,
  ROUND(AVG(paid_total), 0)                       AS avg_paid_per_member,
  ROUND(SUM(paid_part_a) / SUM(part_a_months)
        + SUM(paid_part_b) / SUM(part_b_months), 2) AS pmpm
FROM (
  SELECT *,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt
  FROM member_year WHERE (part_a_months > 0 OR part_b_months > 0) AND yr = 2009
)
GROUP BY 1
ORDER BY MIN(chronic_cnt);

-- 6d. Per-condition cost (2009): members with each condition vs. without it.
-- One row per condition even if nobody (or everybody) has it; the missing
-- side's PMPM and the multiple are then NULL.
WITH m AS (
  SELECT * FROM member_year
  WHERE (part_a_months > 0 OR part_b_months > 0) AND yr = 2009
),
long AS (
  SELECT 'Alzheimer/dementia' AS cond, has_alzheimers AS flag, * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Heart failure',      has_chf,          * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Chronic kidney',     has_ckd,          * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Cancer',             has_cancer,       * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'COPD',               has_copd,         * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Depression',         has_depression,   * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Diabetes',           has_diabetes,     * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Ischemic heart',     has_ihd,          * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Osteoporosis',       has_osteoporosis, * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'RA/OA',              has_ra_oa,        * EXCLUDE (yr) FROM m UNION ALL
  SELECT 'Stroke/TIA',         has_stroke_tia,   * EXCLUDE (yr) FROM m
),
by_flag AS (
  SELECT cond, flag, COUNT(*) AS members,
         SUM(paid_part_a) / SUM(part_a_months)
           + SUM(paid_part_b) / SUM(part_b_months) AS pmpm
  FROM long
  GROUP BY cond, flag
),
pivoted AS (
  SELECT cond,
         COALESCE(SUM(members) FILTER (WHERE flag), 0)::BIGINT     AS members_with,
         COALESCE(SUM(members) FILTER (WHERE NOT flag), 0)::BIGINT AS members_without,
         MAX(pmpm) FILTER (WHERE flag)                     AS pmpm_with,
         MAX(pmpm) FILTER (WHERE NOT flag)                 AS pmpm_without
  FROM by_flag
  GROUP BY cond
)
SELECT
  cond,
  members_with,
  ROUND(100.0 * members_with / (members_with + members_without), 1) AS prevalence_pct,
  ROUND(pmpm_with, 2)                                    AS pmpm_with,
  ROUND(pmpm_without, 2)                                 AS pmpm_without,
  ROUND(pmpm_with / pmpm_without, 2)                     AS cost_multiple
FROM pivoted
ORDER BY pmpm_with DESC NULLS LAST, cond;
