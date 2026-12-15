# Data Dictionary

This project uses CMS DE-SynPUF Medicare Synthetic Public Use File, Sample 1.
All source values are synthetic and are not suitable for real-population inference.

## Derived table: `member_year`

One row per beneficiary per source beneficiary summary year (2008-2010).

| Column | Type | Description |
|---|---|---|
| `yr` | INTEGER | Analysis year: 2008, 2009, or 2010 |
| `member_id` | VARCHAR | Synthetic beneficiary identifier (`DESYNPUF_ID`) |
| `state` | VARCHAR | State mapped from SSA state code |
| `death_dt` | DATE | Date of death (`BENE_DEATH_DT`); the source day is always 01, so only month and year are usable |
| `has_esrd` | BOOLEAN | End-stage renal disease indicator (`BENE_ESRD_IND = 'Y'`) |
| `part_a_months` | INTEGER | Months of Part A (hospital) coverage (`BENE_HI_CVRAGE_TOT_MONS`) |
| `part_b_months` | INTEGER | Months of Part B (medical) coverage (`BENE_SMI_CVRAGE_TOT_MONS`) |
| `has_alzheimers` | BOOLEAN | Alzheimer's/dementia CMS chronic-condition flag |
| `has_chf` | BOOLEAN | Heart failure CMS chronic-condition flag |
| `has_ckd` | BOOLEAN | Chronic kidney disease CMS chronic-condition flag |
| `has_cancer` | BOOLEAN | Cancer CMS chronic-condition flag |
| `has_copd` | BOOLEAN | Chronic obstructive pulmonary disease flag |
| `has_depression` | BOOLEAN | Depression CMS chronic-condition flag |
| `has_diabetes` | BOOLEAN | Diabetes CMS chronic-condition flag |
| `has_ihd` | BOOLEAN | Ischemic heart disease CMS chronic-condition flag |
| `has_osteoporosis` | BOOLEAN | Osteoporosis CMS chronic-condition flag |
| `has_ra_oa` | BOOLEAN | Rheumatoid arthritis/osteoarthritis flag |
| `has_stroke_tia` | BOOLEAN | Stroke/transient ischemic attack flag |
| `paid_ip` | DOUBLE | Medicare-paid inpatient amount in dollars |
| `paid_op` | DOUBLE | Medicare-paid outpatient amount in dollars |
| `paid_carrier` | DOUBLE | Medicare-paid carrier/physician amount in dollars |
| `paid_total` | DOUBLE | `paid_ip + paid_op + paid_carrier` |
| `paid_part_a` | DOUBLE | `paid_ip` if `part_a_months > 0`, else 0; the Part A PMPM numerator |
| `paid_part_b` | DOUBLE | `paid_op + paid_carrier` if `part_b_months > 0`, else 0; the Part B PMPM numerator |

## Derived table: `inpatient_claims`

| Column | Type | Description |
|---|---|---|
| `claim_key` | BIGINT | Surrogate key, numbered in order of source columns so it is the same on every run; the source `CLM_ID` is lossy in the public CSV |
| `member_id` | VARCHAR | Synthetic beneficiary identifier |
| `admit_dt` | DATE | Inpatient admission date |
| `discharge_dt` | DATE | Inpatient discharge date |
| `paid_amt` | DOUBLE | Medicare-paid claim amount in dollars |
| `los_days` | INTEGER | Inpatient length of stay in days |
| `primary_dx` | VARCHAR | Primary ICD-9 diagnosis code |
| `drg` | VARCHAR | Diagnosis-related group code |

## Derived table: `outpatient_claims`

| Column | Type | Description |
|---|---|---|
| `claim_key` | BIGINT | Surrogate outpatient claim key, stable across runs like the inpatient key |
| `member_id` | VARCHAR | Synthetic beneficiary identifier |
| `service_dt` | DATE | Outpatient service date |
| `paid_amt` | DOUBLE | Medicare-paid claim amount in dollars |
| `primary_dx` | VARCHAR | Primary ICD-9 diagnosis code |

## Derived objects

| Name | Type | Description |
|---|---|---|
| `dim_state` | TABLE | SSA state code to state-name lookup |
| `dim_icd9` | TABLE | Verified labels for selected ICD-9 diagnosis codes |
| `claims` | VIEW | Union of inpatient and outpatient claims with setting, date, and primary diagnosis |
| `index_stays` | TABLE | Eligible inpatient stays and a 30-day readmission indicator |
| `model_features` | TABLE | One row per enrolled member per base year (2008, 2009): year-N features and the year-N+1 top-1% label |

## Key definitions

- **PMPM:** `SUM(paid_part_a) / SUM(part_a_months) + SUM(paid_part_b) / SUM(part_b_months)`, over member-years with any Part A or B months. Part A PMPM and Part B PMPM are also reported separately.
- **Chronic:** At least one of the 11 claims-derived chronic-condition flags is true in the member-year; comparisons with unflagged members are affected by claims availability.
- **Readmission:** A subsequent inpatient admission for the same member 1-30 days after an index discharge. Same-day admissions are transfers and are excluded.
- **Readmissions per day:** First readmissions in each window divided by its duration (7 days for the first three windows, 9 for days 22-30); not a risk-adjusted rate.
- **Top 1%:** Members ranked by annual `paid_total`, with `member_id` breaking ties so membership is the same on every run.
- **Next-year table by condition count (08):** 2008 members grouped by chronic-condition count, with the share of members enrolled in 2009 who were in the 2009 top 1% (ranked as in 04a before linking). Members not enrolled in 2009 are counted separately, not dropped.
- **Persistence groups:** Each top-1% member in year N is still top 1%, below top 1%, died in year N, or not enrolled in N+1. In this sample every leaver died.

## Source caveats

- Source chronic flags use 1 for present and 2 for absent.
- ICD-9 leading zeros were stripped from the source CSVs.
- Beneficiary birth dates and the claim `CLM_ID` field are mangled; this analysis uses surrogate keys and does not infer age.
- The 2010 claim history is incomplete; cost and utilization results for 2010 should be interpreted cautiously. The chronic-condition cost queries (6c, 6d) use 2009 for this reason.
- Diagnosis spend uses inpatient and outpatient claims only; carrier (physician) claims are not loaded, so the diagnosis ranking is not total spending by diagnosis.
