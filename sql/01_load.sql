-- Step 1: Load raw CMS DE-SynPUF Sample 1 files into typed tables.
-- Run from the repo root (paths are relative).

-- SSA state codes used by SP_STATE_CODE (not FIPS).
CREATE OR REPLACE TABLE dim_state AS
SELECT * FROM (VALUES
  ('01','AL'),('02','AK'),('03','AZ'),('04','AR'),('05','CA'),('06','CO'),('07','CT'),
  ('08','DE'),('09','DC'),('10','FL'),('11','GA'),('12','HI'),('13','ID'),('14','IL'),
  ('15','IN'),('16','IA'),('17','KS'),('18','KY'),('19','LA'),('20','ME'),('21','MD'),
  ('22','MA'),('23','MI'),('24','MN'),('25','MS'),('26','MO'),('27','MT'),('28','NE'),
  ('29','NV'),('30','NH'),('31','NJ'),('32','NM'),('33','NY'),('34','NC'),('35','ND'),
  ('36','OH'),('37','OK'),('38','OR'),('39','PA'),('40','PR'),('41','RI'),('42','SC'),
  ('43','SD'),('44','TN'),('45','TX'),('46','UT'),('47','VT'),('48','VI'),('49','VA'),
  ('50','WA'),('51','WV'),('52','WI'),('53','WY'),('54','Other')
) AS t(ssa_code, state);

-- One row per member per calendar year (2008-2010).
-- Chronic flags: 1 = condition present, 2 = absent.
CREATE OR REPLACE TABLE member_year AS
WITH src AS (
  SELECT 2008 AS yr, * FROM read_csv('data/raw/DE1_0_2008_Beneficiary_Summary_File_Sample_1.csv', all_varchar=true)
  UNION ALL
  SELECT 2009, * FROM read_csv('data/raw/DE1_0_2009_Beneficiary_Summary_File_Sample_1.csv', all_varchar=true)
  UNION ALL
  SELECT 2010, * FROM read_csv('data/raw/DE1_0_2010_Beneficiary_Summary_File_Sample_1.csv', all_varchar=true)
)
SELECT
  yr,
  DESYNPUF_ID                                   AS member_id,
  COALESCE(d.state, 'Unknown')                  AS state,
  -- Death dates arrive as DD-MM-YYYY with the day set to 01.
  STRPTIME(NULLIF(BENE_DEATH_DT, ''), '%d-%m-%Y')::DATE AS death_dt,
  CAST(BENE_ESRD_IND = 'Y' AS BOOLEAN)          AS has_esrd,
  CAST(BENE_HI_CVRAGE_TOT_MONS  AS INTEGER)     AS part_a_months,   -- Part A (hospital) coverage months
  CAST(BENE_SMI_CVRAGE_TOT_MONS AS INTEGER)     AS part_b_months,   -- Part B (medical) coverage months
  CAST(SP_ALZHDMTA AS INTEGER) = 1              AS has_alzheimers,
  CAST(SP_CHF AS INTEGER) = 1                   AS has_chf,
  CAST(SP_CHRNKIDN AS INTEGER) = 1              AS has_ckd,
  CAST(SP_CNCR AS INTEGER) = 1                  AS has_cancer,
  CAST(SP_COPD AS INTEGER) = 1                  AS has_copd,
  CAST(SP_DEPRESSN AS INTEGER) = 1              AS has_depression,
  CAST(SP_DIABETES AS INTEGER) = 1              AS has_diabetes,
  CAST(SP_ISCHMCHT AS INTEGER) = 1              AS has_ihd,
  CAST(SP_OSTEOPRS AS INTEGER) = 1              AS has_osteoporosis,
  CAST(SP_RA_OA AS INTEGER) = 1                 AS has_ra_oa,
  CAST(SP_STRKETIA AS INTEGER) = 1              AS has_stroke_tia,
  CAST(MEDREIMB_IP  AS DOUBLE)                  AS paid_ip,         -- Medicare-paid inpatient
  CAST(MEDREIMB_OP  AS DOUBLE)                  AS paid_op,         -- outpatient
  CAST(MEDREIMB_CAR AS DOUBLE)                  AS paid_carrier,    -- physician / carrier
  CAST(MEDREIMB_IP AS DOUBLE) + CAST(MEDREIMB_OP AS DOUBLE) + CAST(MEDREIMB_CAR AS DOUBLE) AS paid_total,
  -- PMPM numerators matched to their coverage. Inpatient is Part A; hospital
  -- outpatient and carrier (physician) are both Part B. Spend in a year with
  -- no months of the matching coverage is left out, like its zero months.
  CASE WHEN CAST(BENE_HI_CVRAGE_TOT_MONS AS INTEGER) > 0
       THEN CAST(MEDREIMB_IP AS DOUBLE) ELSE 0 END AS paid_part_a,
  CASE WHEN CAST(BENE_SMI_CVRAGE_TOT_MONS AS INTEGER) > 0
       THEN CAST(MEDREIMB_OP AS DOUBLE) + CAST(MEDREIMB_CAR AS DOUBLE) ELSE 0 END AS paid_part_b
FROM src
LEFT JOIN dim_state d ON d.ssa_code = LPAD(src.SP_STATE_CODE, 2, '0');

-- Inpatient claims. CLM_ID is corrupted to scientific notation in the public
-- CSVs (99 distinct values), so a surrogate key is generated instead.
-- The key is ordered on source columns, ending with the whole row (src), so
-- each claim gets the same key on every run whatever order DuckDB reads rows.
-- Rows that tie on everything are identical, so their order cannot matter.
CREATE OR REPLACE TABLE inpatient_claims AS
SELECT
  ROW_NUMBER() OVER (ORDER BY src.DESYNPUF_ID, src.CLM_FROM_DT, src.CLM_THRU_DT,
                              src.CLM_ID, src.SEGMENT, src.PRVDR_NUM, src.CLM_PMT_AMT, src)
                                                         AS claim_key,
  DESYNPUF_ID                                            AS member_id,
  STRPTIME(CLM_ADMSN_DT, '%Y%m%d')::DATE                 AS admit_dt,
  STRPTIME(NCH_BENE_DSCHRG_DT, '%Y%m%d')::DATE           AS discharge_dt,
  CAST(CLM_PMT_AMT AS DOUBLE)                            AS paid_amt,
  CAST(CLM_UTLZTN_DAY_CNT AS INTEGER)                    AS los_days,
  NULLIF(ICD9_DGNS_CD_1, '')                             AS primary_dx,
  CLM_DRG_CD                                             AS drg
FROM read_csv('data/raw/DE1_0_2008_to_2010_Inpatient_Claims_Sample_1.csv', all_varchar=true) src;

CREATE OR REPLACE TABLE outpatient_claims AS
SELECT
  ROW_NUMBER() OVER (ORDER BY src.DESYNPUF_ID, src.CLM_FROM_DT, src.CLM_THRU_DT,
                              src.CLM_ID, src.SEGMENT, src.PRVDR_NUM, src.CLM_PMT_AMT, src)
                                                         AS claim_key,
  DESYNPUF_ID                                            AS member_id,
  STRPTIME(CLM_FROM_DT, '%Y%m%d')::DATE                  AS service_dt,
  CAST(CLM_PMT_AMT AS DOUBLE)                            AS paid_amt,
  NULLIF(ICD9_DGNS_CD_1, '')                             AS primary_dx
FROM read_csv('data/raw/DE1_0_2008_to_2010_Outpatient_Claims_Sample_1.csv', all_varchar=true) src;

-- Unified claim view for diagnosis analysis.
CREATE OR REPLACE VIEW claims AS
SELECT 'IP' AS setting, claim_key, member_id, admit_dt AS service_dt, paid_amt, primary_dx FROM inpatient_claims
UNION ALL
SELECT 'OP', claim_key, member_id, service_dt, paid_amt, primary_dx FROM outpatient_claims;
