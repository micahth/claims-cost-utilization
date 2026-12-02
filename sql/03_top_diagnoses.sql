-- Q2: Top 10 diagnoses driving total spend.
-- Each claim's paid amount is attributed to its PRIMARY diagnosis only, so
-- spend is never double counted across the up-to-10 diagnosis fields.
-- Scope: inpatient + outpatient claim files (the carrier file is not part of
-- the public sample mirror used here).

-- Lookup limited to codes I can verify. No code in the source CSVs starts with
-- '0' (leading zeros were stripped upstream), so '389' is septicemia 0389
-- (100% inpatient, ~$14.6K/claim) rather than ICD-9 389.x hearing loss.
CREATE OR REPLACE TABLE dim_icd9 AS
SELECT * FROM (VALUES
  ('V5789', 'Rehabilitation care, other specified'),
  ('389',   'Septicemia, unspecified (0389; leading zero lost in source)'),
  ('41401', 'Coronary atherosclerosis, native vessel'),
  ('486',   'Pneumonia, organism unspecified'),
  ('41071', 'Subendocardial infarction, initial episode'),
  ('51881', 'Acute respiratory failure'),
  ('71536', 'Localized osteoarthrosis NOS, lower leg'),
  ('4280',  'Congestive heart failure, unspecified'),
  ('49121', 'Obstructive chronic bronchitis w/ acute exacerbation'),
  ('5070',  'Pneumonitis due to inhalation of food/vomit (aspiration)'),
  ('4019',  'Hypertension, unspecified'),
  ('25000', 'Diabetes mellitus type II, uncomplicated'),
  ('42731', 'Atrial fibrillation'),
  ('5849',  'Acute kidney failure, unspecified'),
  ('5990',  'Urinary tract infection, site not specified')
) AS t(icd9, description);

WITH dx_spend AS (
  SELECT
    primary_dx,
    COUNT(*)                                         AS claims,
    COUNT(DISTINCT member_id)                        AS members,
    SUM(paid_amt)                                    AS total_paid,
    SUM(CASE WHEN setting = 'IP' THEN paid_amt END)  AS ip_paid
  FROM claims
  WHERE primary_dx IS NOT NULL
  GROUP BY primary_dx
),
ranked AS (
  SELECT *,
         SUM(total_paid) OVER ()                                    AS grand_total,
         ROW_NUMBER() OVER (ORDER BY total_paid DESC)               AS rnk
  FROM dx_spend
)
SELECT
  rnk,
  r.primary_dx                                       AS icd9,
  COALESCE(d.description, '(description not in lookup)') AS description,
  claims, members,
  ROUND(total_paid, 0)                               AS total_paid,
  ROUND(100.0 * total_paid / grand_total, 2)         AS pct_of_total,
  ROUND(100.0 * SUM(total_paid) OVER (ORDER BY rnk) / grand_total, 2) AS cum_pct,
  ROUND(total_paid / claims, 0)                      AS avg_paid_per_claim,
  ROUND(100.0 * COALESCE(ip_paid, 0) / total_paid, 1) AS pct_inpatient
FROM ranked r
LEFT JOIN dim_icd9 d ON d.icd9 = r.primary_dx
WHERE rnk <= 10
ORDER BY rnk;
