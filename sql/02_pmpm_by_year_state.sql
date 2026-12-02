-- Q1: PMPM (per member per month) by year and state.
-- PMPM = total paid / total member months. Ratio of sums, NOT an average of
-- member-level ratios, so members with more coverage weigh proportionally.
-- Paid = Medicare reimbursement across inpatient + outpatient + carrier.
-- Members with zero coverage months are excluded from numerator and denominator.

-- 2a. National trend by year
SELECT
  yr,
  COUNT(*)                                          AS members,
  SUM(member_months)                                AS member_months,
  ROUND(SUM(paid_total), 0)                         AS total_paid,
  ROUND(SUM(paid_total) / SUM(member_months), 2)    AS pmpm,
  ROUND(SUM(paid_ip)      / SUM(member_months), 2)  AS pmpm_ip,
  ROUND(SUM(paid_op)      / SUM(member_months), 2)  AS pmpm_op,
  ROUND(SUM(paid_carrier) / SUM(member_months), 2)  AS pmpm_carrier
FROM member_year
WHERE member_months > 0
GROUP BY yr
ORDER BY yr;

-- 2b. By state and year, with each state's PMPM indexed to that year's national PMPM.
-- States with fewer than 500 members in a year are dropped (unstable PMPM).
WITH state_year AS (
  SELECT yr, state,
         COUNT(*)            AS members,
         SUM(member_months)  AS member_months,
         SUM(paid_total)     AS total_paid
  FROM member_year
  WHERE member_months > 0
  GROUP BY yr, state
),
national AS (
  SELECT yr, SUM(total_paid) / SUM(member_months) AS nat_pmpm
  FROM state_year GROUP BY yr
)
SELECT
  s.yr, s.state, s.members, s.member_months,
  ROUND(s.total_paid / s.member_months, 2)                 AS pmpm,
  ROUND(s.total_paid / s.member_months / n.nat_pmpm, 2)    AS index_vs_national,
  RANK() OVER (PARTITION BY s.yr ORDER BY s.total_paid / s.member_months DESC) AS pmpm_rank
FROM state_year s
JOIN national n USING (yr)
WHERE s.members >= 500
ORDER BY s.yr, pmpm_rank;
