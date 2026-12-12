-- Q5: Members with chronic conditions vs. without: cost comparison.
-- Chronic = at least one of the 11 CMS chronic-condition flags in that year.
-- Cost metrics are per member-year and PMPM (ratio of sums).

WITH flagged AS (
  SELECT *,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt
  FROM member_year
  WHERE member_months > 0
)
-- 6a. Chronic vs. non-chronic, by year and overall
SELECT
  COALESCE(CAST(yr AS VARCHAR), 'ALL')                         AS yr,
  CASE WHEN chronic_cnt > 0 THEN 'Chronic' ELSE 'No chronic' END AS cohort,
  COUNT(*)                                                     AS members,
  ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY yr), 1) AS pct_of_members,
  ROUND(AVG(paid_total), 0)                                    AS avg_paid_per_member,
  ROUND(MEDIAN(paid_total), 0)                                 AS median_paid_per_member,
  ROUND(SUM(paid_total) / SUM(member_months), 2)               AS pmpm,
  ROUND(100.0 * SUM(paid_total) / SUM(SUM(paid_total)) OVER (PARTITION BY yr), 1) AS pct_of_total_cost
FROM flagged
GROUP BY ROLLUP (yr), (chronic_cnt > 0)
HAVING (chronic_cnt > 0) IS NOT NULL
ORDER BY yr, cohort DESC;

-- 6b. Cost multiple vs. no-chronic cohort, by year
WITH flagged AS (
  SELECT yr, member_months, paid_total, paid_ip, paid_op, paid_carrier,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) > 0 AS is_chronic
  FROM member_year WHERE member_months > 0
),
pm AS (
  SELECT yr, is_chronic,
         SUM(paid_total) / SUM(member_months)   AS pmpm,
         SUM(paid_ip) / SUM(member_months)      AS pmpm_ip,
         SUM(paid_op) / SUM(member_months)      AS pmpm_op,
         SUM(paid_carrier) / SUM(member_months) AS pmpm_car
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

-- 6c. Dose-response: cost by number of chronic conditions (2009)
SELECT
  CASE WHEN chronic_cnt >= 6 THEN '6+' ELSE CAST(chronic_cnt AS VARCHAR) END AS chronic_conditions,
  COUNT(*)                                        AS members,
  ROUND(AVG(paid_total), 0)                       AS avg_paid_per_member,
  ROUND(SUM(paid_total) / SUM(member_months), 2)  AS pmpm
FROM (
  SELECT *,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt
  FROM member_year WHERE member_months > 0 AND yr = 2009
)
GROUP BY 1
ORDER BY MIN(chronic_cnt);

-- 6d. Per-condition cost (2010): members with each condition vs. without it.
WITH m AS (SELECT * FROM member_year WHERE member_months > 0 AND yr = 2010),
long AS (
  SELECT 'Alzheimer/dementia' AS cond, has_alzheimers AS flag, paid_total, member_months FROM m UNION ALL
  SELECT 'Heart failure',      has_chf,          paid_total, member_months FROM m UNION ALL
  SELECT 'Chronic kidney',     has_ckd,          paid_total, member_months FROM m UNION ALL
  SELECT 'Cancer',             has_cancer,       paid_total, member_months FROM m UNION ALL
  SELECT 'COPD',               has_copd,         paid_total, member_months FROM m UNION ALL
  SELECT 'Depression',         has_depression,   paid_total, member_months FROM m UNION ALL
  SELECT 'Diabetes',           has_diabetes,     paid_total, member_months FROM m UNION ALL
  SELECT 'Ischemic heart',     has_ihd,          paid_total, member_months FROM m UNION ALL
  SELECT 'Osteoporosis',       has_osteoporosis, paid_total, member_months FROM m UNION ALL
  SELECT 'RA/OA',              has_ra_oa,        paid_total, member_months FROM m UNION ALL
  SELECT 'Stroke/TIA',         has_stroke_tia,   paid_total, member_months FROM m
)
SELECT
  cond,
  COUNT(*) FILTER (WHERE flag)                                              AS members_with,
  ROUND(100.0 * COUNT(*) FILTER (WHERE flag) / COUNT(*), 1)                 AS prevalence_pct,
  ROUND(SUM(paid_total) FILTER (WHERE flag)     / SUM(member_months) FILTER (WHERE flag), 2)     AS pmpm_with,
  ROUND(SUM(paid_total) FILTER (WHERE NOT flag) / SUM(member_months) FILTER (WHERE NOT flag), 2) AS pmpm_without,
  ROUND((SUM(paid_total) FILTER (WHERE flag)     / SUM(member_months) FILTER (WHERE flag))
      / (SUM(paid_total) FILTER (WHERE NOT flag) / SUM(member_months) FILTER (WHERE NOT flag)), 2) AS cost_multiple
FROM long
GROUP BY cond
ORDER BY pmpm_with DESC;
