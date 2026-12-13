-- Q1: PMPM (per member per month) by year and state.
-- Each piece of spending is divided by months of the coverage that pays for it:
--   Part A PMPM = inpatient paid / Part A months
--   Part B PMPM = (outpatient + carrier paid) / Part B months
--   PMPM        = Part A PMPM + Part B PMPM
-- Each piece is a ratio of sums, NOT an average of member-level ratios, so
-- members with more coverage weigh proportionally. PMPM is the expected
-- monthly cost of a member with both parts. A member-year is included if it
-- has any Part A or Part B months; spend in a year with no months of the
-- matching coverage is left out (see paid_part_a / paid_part_b in 01_load.sql).

-- 2a. National trend by year
SELECT
  yr,
  COUNT(*)                                                    AS members,
  SUM(part_a_months)                                          AS part_a_months,
  SUM(part_b_months)                                          AS part_b_months,
  ROUND(SUM(paid_total), 0)                                   AS total_paid,
  ROUND(SUM(paid_part_a) / SUM(part_a_months)
        + SUM(paid_part_b) / SUM(part_b_months), 2)           AS pmpm,
  ROUND(SUM(paid_part_a) / SUM(part_a_months), 2)             AS pmpm_part_a,
  ROUND(SUM(paid_part_b) / SUM(part_b_months), 2)             AS pmpm_part_b,
  ROUND(SUM(paid_op)      FILTER (WHERE part_b_months > 0)
        / SUM(part_b_months), 2)                              AS pmpm_op,
  ROUND(SUM(paid_carrier) FILTER (WHERE part_b_months > 0)
        / SUM(part_b_months), 2)                              AS pmpm_carrier
FROM member_year
WHERE part_a_months > 0 OR part_b_months > 0
GROUP BY yr
ORDER BY yr;

-- 2b. By state and year, with each state's PMPM indexed to that year's national PMPM.
-- States with fewer than 500 members in a year are dropped (unstable PMPM).
WITH state_year AS (
  SELECT yr, state,
         COUNT(*)            AS members,
         SUM(part_a_months)  AS part_a_months,
         SUM(part_b_months)  AS part_b_months,
         SUM(paid_part_a)    AS paid_part_a,
         SUM(paid_part_b)    AS paid_part_b
  FROM member_year
  WHERE part_a_months > 0 OR part_b_months > 0
  GROUP BY yr, state
),
state_pmpm AS (
  SELECT *,
         paid_part_a / part_a_months                              AS pmpm_part_a,
         paid_part_b / part_b_months                              AS pmpm_part_b,
         paid_part_a / part_a_months + paid_part_b / part_b_months AS pmpm
  FROM state_year
),
national AS (
  SELECT yr, SUM(paid_part_a) / SUM(part_a_months)
             + SUM(paid_part_b) / SUM(part_b_months) AS nat_pmpm
  FROM state_year GROUP BY yr
)
SELECT
  s.yr, s.state, s.members, s.part_a_months, s.part_b_months,
  ROUND(s.pmpm, 2)                                  AS pmpm,
  ROUND(s.pmpm_part_a, 2)                           AS pmpm_part_a,
  ROUND(s.pmpm_part_b, 2)                           AS pmpm_part_b,
  ROUND(s.pmpm / n.nat_pmpm, 2)                     AS index_vs_national,
  RANK() OVER (PARTITION BY s.yr ORDER BY s.pmpm DESC) AS pmpm_rank
FROM state_pmpm s
JOIN national n USING (yr)
WHERE s.members >= 500
ORDER BY s.yr, pmpm_rank;
