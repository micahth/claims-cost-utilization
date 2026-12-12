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
| `member_months` | INTEGER | Months of Part A coverage (`BENE_HI_CVRAGE_TOT_MONS`) |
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

## Derived table: `inpatient_claims`

| Column | Type | Description |
|---|---|---|
| `claim_key` | BIGINT | Surrogate key; the source `CLM_ID` is lossy in the public CSV |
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
| `claim_key` | BIGINT | Surrogate outpatient claim key |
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

## Key definitions

- **PMPM:** `SUM(paid_total) / SUM(member_months)`, excluding zero-month members.
- **Chronic:** At least one of the 11 chronic-condition flags is true in the member-year.
- **Readmission:** A subsequent inpatient admission for the same member 1-30 days after an index discharge. Same-day admissions are transfers and are excluded.
- **Top 1%:** Members ranked by annual `paid_total`, breaking ties by member ID; membership is determined by row rank.
- **Next-year segments:** 2008 chronic-condition count linked to 2009 top-1%
  spending, ranked across all eligible 2009 members before joining. Both
  member-years must have positive Part A months; lift uses the linked population.

## Source caveats

- Source chronic flags use 1 for present and 2 for absent.
- ICD-9 leading zeros were stripped from the source CSVs.
- Beneficiary birth dates and the claim `CLM_ID` field are mangled; this analysis uses surrogate keys and does not infer age.
- The 2010 claim history is incomplete; cost and utilization results for 2010 should be interpreted cautiously.
- Diagnosis spend excludes carrier/physician claims. Year-to-year associations
  are weakened by the synthetic data generation and do not establish predictive performance.
