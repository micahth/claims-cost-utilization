-- Q4: 30-day all-cause hospital readmission rate (inpatient self-join).
--
-- Definitions
--   Index stay : any inpatient claim with a discharge date.
--                Only discharges on or before 2010-12-01 are eligible so the
--                full 30-day window falls inside the data.
--   Readmission: a later inpatient admission for the same member that begins
--                1-30 days after the index discharge. Day 0 (same-day
--                admission) is treated as a transfer / continuation, not a
--                readmission.
--   Rate       : index stays with >= 1 readmission / eligible index stays.
--                Each index stay counts once even with multiple readmissions.

CREATE OR REPLACE TABLE index_stays AS
SELECT
  i1.claim_key,
  i1.member_id,
  i1.discharge_dt,
  i1.paid_amt,
  EXISTS (
    SELECT 1
    FROM inpatient_claims i2
    WHERE i2.member_id = i1.member_id
      AND i2.claim_key <> i1.claim_key
      AND i2.admit_dt BETWEEN i1.discharge_dt + INTERVAL 1 DAY
                          AND i1.discharge_dt + INTERVAL 30 DAY
  ) AS readmitted_30d
FROM inpatient_claims i1
WHERE i1.discharge_dt IS NOT NULL
  AND i1.discharge_dt <= DATE '2010-12-31' - INTERVAL 30 DAY;

-- 5a. Overall and by discharge year
SELECT
  COALESCE(CAST(YEAR(discharge_dt) AS VARCHAR), 'ALL') AS discharge_year,
  COUNT(*)                                             AS index_stays,
  COUNT(*) FILTER (WHERE readmitted_30d)               AS readmissions,
  ROUND(100.0 * AVG(readmitted_30d::INT), 2)           AS readmit_rate_pct
FROM index_stays
GROUP BY ROLLUP (YEAR(discharge_dt))
ORDER BY discharge_year;

-- 5b. Explicit pair-level self-join: time-to-readmit distribution and the
-- cost of the readmission claims (first readmission per index stay only).
WITH pairs AS (
  SELECT
    i1.claim_key AS index_key,
    i2.claim_key AS readmit_key,
    i2.paid_amt  AS readmit_paid,
    DATE_DIFF('day', i1.discharge_dt, i2.admit_dt) AS days_to_readmit,
    ROW_NUMBER() OVER (PARTITION BY i1.claim_key ORDER BY i2.admit_dt, i2.claim_key) AS nth
  FROM inpatient_claims i1
  JOIN inpatient_claims i2
    ON  i2.member_id = i1.member_id
    AND i2.claim_key <> i1.claim_key
    AND i2.admit_dt BETWEEN i1.discharge_dt + INTERVAL 1 DAY
                        AND i1.discharge_dt + INTERVAL 30 DAY
  WHERE i1.discharge_dt <= DATE '2010-12-31' - INTERVAL 30 DAY
)
,
bucketed AS (
  SELECT *,
    CASE WHEN days_to_readmit <= 7  THEN '1-7 days'
       WHEN days_to_readmit <= 14 THEN '8-14 days'
       WHEN days_to_readmit <= 21 THEN '15-21 days'
       ELSE '22-30 days' END AS "window",
    CASE WHEN days_to_readmit <= 21 THEN 7 ELSE 9 END AS days_in_window
  FROM pairs
  WHERE nth = 1
)
SELECT "window", MIN(days_to_readmit) AS window_order, days_in_window,
  COUNT(*) AS readmissions,
  ROUND(COUNT(*)::DOUBLE / days_in_window, 1) AS readmissions_per_day,
  ROUND(AVG(readmit_paid), 0) AS avg_readmit_paid,
  ROUND(SUM(readmit_paid), 0) AS total_readmit_paid
FROM bucketed
GROUP BY "window", days_in_window
ORDER BY MIN(days_to_readmit);

-- 5c. Readmission rate by index primary diagnosis (top 10 by volume, >= 100 stays)
SELECT
  ip.primary_dx                                  AS index_dx,
  COUNT(*)                                       AS index_stays,
  ROUND(100.0 * AVG(s.readmitted_30d::INT), 2)   AS readmit_rate_pct
FROM index_stays s
JOIN inpatient_claims ip USING (claim_key)
WHERE ip.primary_dx IS NOT NULL
GROUP BY ip.primary_dx
HAVING COUNT(*) >= 100
ORDER BY index_stays DESC
LIMIT 10;

-- 5d. Sensitivity check with LEAD(): only looks at the NEXT admission, so it is a
-- lower bound on 5a. It misses readmissions hidden behind a same-day transfer or
-- overlapping claim (~2.2K such back-to-back claims in this sample).
WITH ordered AS (
  SELECT
    claim_key, discharge_dt,
    LEAD(admit_dt) OVER (PARTITION BY member_id ORDER BY admit_dt, claim_key) AS next_admit
  FROM inpatient_claims
)
SELECT
  COUNT(*) AS index_stays,
  COUNT(*) FILTER (WHERE DATE_DIFF('day', discharge_dt, next_admit) BETWEEN 1 AND 30) AS readmissions_lead,
  ROUND(100.0 * COUNT(*) FILTER (WHERE DATE_DIFF('day', discharge_dt, next_admit) BETWEEN 1 AND 30)
        / COUNT(*), 2) AS readmit_rate_pct_lead
FROM ordered
WHERE discharge_dt IS NOT NULL
  AND discharge_dt <= DATE '2010-12-31' - INTERVAL 30 DAY;
