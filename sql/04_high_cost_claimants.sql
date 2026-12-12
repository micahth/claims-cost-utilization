-- Q3: High-cost claimants: top 1% of members and their share of total cost.
-- Cost = Medicare paid (IP + OP + carrier) from the beneficiary summary file.

-- 4a. Top 1% by year: share of spend, threshold, and profile.
WITH ranked AS (
  SELECT
    yr, member_id, paid_total, paid_ip,
    (has_alzheimers::INT + has_chf::INT + has_ckd::INT + has_cancer::INT + has_copd::INT
     + has_depression::INT + has_diabetes::INT + has_ihd::INT + has_osteoporosis::INT
     + has_ra_oa::INT + has_stroke_tia::INT) AS chronic_cnt,
    ROW_NUMBER() OVER (PARTITION BY yr ORDER BY paid_total DESC, member_id) AS rn,
    COUNT(*)     OVER (PARTITION BY yr)                          AS n
  FROM member_year
  WHERE member_months > 0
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

-- 4b. Persistence: of members in the top 1% in year N, what share are again
-- top 1% in year N+1? (Self-join on member across consecutive years.)
WITH ranked AS (
  SELECT yr, member_id,
         ROW_NUMBER() OVER (PARTITION BY yr ORDER BY paid_total DESC, member_id) <=
           CEIL(0.01 * COUNT(*) OVER (PARTITION BY yr)) AS is_top1
  FROM member_year
  WHERE member_months > 0
)
SELECT
  a.yr AS base_year,
  COUNT(*)                                                    AS top1pct_members,
  COUNT(*) FILTER (WHERE b.is_top1)                           AS still_top1pct_next_yr,
  ROUND(100.0 * COUNT(*) FILTER (WHERE b.is_top1) / COUNT(*), 1) AS persistence_pct
FROM ranked a
JOIN ranked b ON b.member_id = a.member_id AND b.yr = a.yr + 1
WHERE a.is_top1
GROUP BY a.yr
ORDER BY a.yr;
