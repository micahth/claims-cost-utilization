# Medicare claims costs and utilization, 2008–2010

**[Open the live dashboard](https://micahth.github.io/claims-cost-utilization/dashboard.html)** · Python, DuckDB SQL and pandas on CMS
synthetic Medicare claims

[![Dashboard: PMPM by year, top-1% cost share, readmissions per day and PMPM by chronic-condition count](images/dashboard.png)](https://micahth.github.io/claims-cost-utilization/dashboard.html)

## Question

How do Medicare spending, chronic-condition burden, high-cost-member
concentration, and readmissions vary in CMS's synthetic claims sample? Can
next year's high-cost members be predicted? And what can these records
reliably tell us?

## Five key findings

1. **PMPM rose 5% from 2008 to 2009,** from $364.03 to $382.76. Partial 2010
   ($227.44) is not comparable and is left out of the trend. All of the growth
   came from Part B (outpatient and physician), which rose 13%, from $167.13
   to $189.13. Part A (inpatient) actually fell slightly, from $196.90 to
   $193.64.
2. **PMPM climbs with chronic-condition count,** from $28 for members with no
   flagged conditions to $1,055 for those with six or more in 2009. The
   gradient is descriptive, not causal; see Limitations. Partial 2010 shows a
   much flatter $34 to $726, but that is at least partly because thinner
   claims mean fewer conditions get flagged: 6,619 members had six or more in
   2010 against 17,923 in 2009.
3. **Top 1% of members = 14–18% of spend.** Their share was 17.7% in 2008 and
   13.7% in 2009; the top 10% accounted for 55–66%.
4. **Readmissions peak in the first week, but most come later.** First
   readmissions average 279.3 per day in days 1–7 against 183.0 in days
   22–30, yet 71.1% occur after day 7. The pooled 30-day rate is 10.2%
   (6,767 of 66,460 index stays, 2008–2010).
5. **A model beats last year's spending, but that is a low bar.** Trained on
   2008→2009 and tested on 2009→2010, a gradient boosting model flags 1% of
   members, and 11.2% of them land in the next year's top 1%. Simply picking
   last year's top spenders gets 4.0%, so the model roughly triples the hit
   rate. But being right about one in nine flagged members is not
   particularly impressive, and SynPUF's weak links across years appear to
   cap what any model can do here.

## SQL highlight: 30-day readmissions

The readmission flag is a correlated self-join on the inpatient claims table
(from [`sql/05_readmissions.sql`](sql/05_readmissions.sql)). `EXISTS` counts
each index stay once even with several readmissions, a day-0 admission is
treated as a transfer, and only discharges with a full 30-day follow-up window
are eligible.

```sql
CREATE OR REPLACE TABLE index_stays AS
SELECT
  i1.claim_key,
  i1.member_id,
  i1.discharge_dt,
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
```

The same file pairs each stay with its first readmission using
`ROW_NUMBER()` for the timing chart, and checks the result against a `LEAD()`
version that only looks at the next admission.

## What a health plan would do with this

These are synthetic records, so the recommendations show how a plan would act
on the same analysis run on its own claims.

1. **Consider both chronic-condition burden and prior spending** when
   targeting care management, and validate their predictive value on real
   claims. The synthetic 4–8% persistence figures do not justify discounting
   last year's spend. The model in finding 5 shows the method, at least for
   now, and would need to be refit on real claims before anyone used it to
   pick members.
2. **Investigate ischemic heart disease, kidney disease and diabetes.** These
   conditions carry the largest unadjusted cost multiples in 2009 (4.6x, 4.3x
   and 4.1x); claims-derived flags and overlapping conditions limit
   comparisons. Ischemic heart disease and diabetes are also the two most
   common flags (50% and 44% of members), so their multiples may be inflated
   by a comparison group that is mostly members with few or no claims.
3. **Follow up for the full month after discharge.** Because readmissions are
   concentrated early but 71% occur after day 7, a single early follow-up
   would not cover the whole risk window. Mean readmission payment is about
   $10K, not necessarily avoidable cost.
4. **Investigate hospital spending.** Inpatient care is 85–87% of top-1%
   members' cost in 2008–2009; this does not establish avoidability.

## Skills

Python, DuckDB SQL, pandas, scikit-learn, claims data cleaning, window
functions and self-joins, healthcare cost and utilization analysis, predictive
modeling, automated testing, and a reproducible HTML dashboard generated from
the query outputs.

## Reproduce

This project analyzes CMS DE-SynPUF Sample 1 (2008–2010): approximately 116K
members, 66.8K inpatient claims, and 790.8K outpatient claims. Install the
dependencies, download the source files, run the SQL pipeline, and run tests:

```bash
python -m pip install -r requirements.txt
python scripts/download_data.py   # downloads to data/raw/
python scripts/run_analysis.py    # runs sql/*.sql and writes output/*.csv
python scripts/train_model.py     # trains the high-cost model, writes output/07_*.csv
python scripts/build_dashboard.py # rebuilds dashboard.html from outputs
python -m pytest
```

The analysis is organized in `sql/`: table loading and data preparation,
PMPM by year and state, top diagnoses, high-cost claimants, readmissions,
chronic versus non-chronic costs, features for the high-cost model, and a
next-year table by condition count. The pipeline exports each query result to
`output/`, and a test fails if `dashboard.html` no longer matches those CSVs. Key definitions:

- **Cost:** Medicare paid (`MEDREIMB_IP + OP + CAR`) from the beneficiary
  summary. Inpatient totals reconcile to within about 2% of inpatient claims.
- **PMPM:** each type of spending divided by the months of the coverage that
  pays for it: inpatient paid over Part A months, plus outpatient and
  physician paid over Part B months. Each piece is a ratio of sums. A
  member-year counts if it has any Part A or Part B months. Spending in a year
  with no months of the matching coverage is left out, which comes to less
  than 0.5% of dollars.
- **Diagnosis spend:** each claim's payment is attributed to its primary
  diagnosis only. Only inpatient and outpatient claims are used, since the
  carrier (physician) claims file is not loaded, so the ranking is not total
  spending by diagnosis.
- **Chronic:** at least one of the 11 CMS chronic-condition flags in that year.
- **Readmission:** a same-member inpatient admission 1–30 days after discharge;
  day 0 is treated as a transfer, and index stays need a full 30-day follow-up.
- **High-cost model:** predicts whether a member will be in the next year's
  top 1% from this year's costs, coverage months, chronic-condition flags,
  ESRD status, and inpatient and outpatient use. Inpatient days count only
  the nights inside that year, so a stay that runs past December 31 does not
  leak the next year into the features. Race and sex are not used.
  Members with no coverage months the next year are left out of training and
  counted in `output/07_high_cost_model_excluded.csv`. Roughly a quarter of
  them in 2008 and most of them in 2009 had died. Logistic regression and gradient
  boosting are each compared with two simple baselines: last year's spending
  and the number of chronic conditions.
- **Next-year table by condition count:** `sql/08_next_year_by_chronic_count.sql`
  shows the same chronic-count signal as a plain table. Of members with six or
  more conditions in 2008, 3.68% were in the 2009 top 1%, against 0.11% of
  members with none. That group was 14% of members enrolled in both years
  but half (528 of 1,063) of the 2009 top 1%. Members not enrolled in 2009
  are counted in their own column, and most of them (5,914 of 7,002) had no
  flagged conditions in 2008. This is a description, not a validated
  prediction, and SynPUF's weak links across years apply here as well.

## Limitations

- **2010 claims are incomplete.** Inpatient discharges taper through the year
  (324 in December 2010 versus about 2,400 per month in 2008), understating
  2010 PMPM and cost shares. Use 2008–2009 for trends.
- **Readmission timing reflects synthetic data generation.** The rate declines
  from 15.5% for 2008 discharges to 4.3% for 2010; this is not a clinical
  trend. The pooled rate is below typical Medicare rates.
- **High-cost persistence is likely distorted by synthesis.** Only 8.3% of
  the 2008 top 1% stayed there in 2009, and 4.1% from 2009 into partial 2010.
  Another 0.7% and 1.0%, respectively, died during the base year, and they are
  counted as a separate group rather than dropped. Nobody left the sample for
  any other reason. Among members still enrolled the next year, the figures
  are 8.4% and 4.1%.
  SynPUF weakens within-person relationships across years, so both figures
  are suspect, especially the second, and they are not evidence that high
  costs are episodic. Real-claims studies find
  substantially more persistence, though definitions differ: one
  [Medicare study](https://pubmed.ncbi.nlm.nih.gov/30615516/) found 28.1% of
  the top 10% remained there for *both* subsequent years, not the top-1%
  one-year measure used here. CMS cautions that
  [DE-SynPUF has limited inferential value](https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files/cms-2008-2010-data-entrepreneurs-synthetic-public-use-file-de-synpuf).
- **The high-cost model inherits the same weakness.** Its test year is
  partial 2010, and synthesis blurs the link between a member's years, which
  is exactly the link the model depends on. Treat its scores as a
  demonstration of the method. [Synthea](https://github.com/synthetichealth/synthea)
  simulates each patient's history as one continuous record, so it would
  keep those links and is perhaps a better test bed for this model.
- **Chronic-condition comparisons are circular.** CMS flags are based on
  claims; members without claims cannot have a flag. Their inclusion in the
  no-condition group inflates the apparent contrast: flagged member-years
  account for 97.3% of cost largely by construction, and the no-flag median
  cost is $0. Condition-count
  gradients remain descriptive, and comorbidity is not adjusted for.
- **The source CSVs are lossy.** Claim IDs are in scientific notation, ICD-9
  codes have lost leading zeros, and birth dates are mangled. Surrogate claim
  keys are used, and they are numbered in a fixed order of the source columns
  so that each claim gets the same key on every run. No age analysis is
  performed.
- **These are synthetic records.** Use the results to demonstrate methods, not
  to draw conclusions about real Medicare populations. The carrier claims file
  is not loaded; physician spend is captured only in the beneficiary summary.

With real claims, risk-adjust comparisons for age, comorbidity and coverage,
apply a validated planned-readmission exclusion and enrollment/follow-up
criteria, and load the carrier claims file for physician-level diagnoses,
services and costs. Beneficiary-summary carrier totals alone cannot support
that detail.

## How to cite

Holmquist, M. (2026). *Medicare claims costs and utilization, 2008–2010*
[Computer software]. GitHub. https://github.com/micahth/claims-cost-utilization

## Data Source & Citation

This project uses Sample 1 of the CMS 2008–2010 Data Entrepreneurs' Synthetic Public Use File (DE-SynPUF), published by the Centers for Medicare & Medicaid Services (CMS, 2013).

### Reference

Centers for Medicare & Medicaid Services. (2013). *CMS linkable 2008–2010 Medicare Data Entrepreneurs' Synthetic Public Use File (DE-SynPUF)* (Version DE1.0, Sample 1) [Data set]. https://www.cms.gov/Research-Statistics-Data-and-Systems/Downloadable-Public-Use-Files/SynPUFs/DESample01

The DE-SynPUF is synthetic data. CMS built it to look like real Medicare claims while protecting beneficiary privacy, so the results here show the methods and are not findings about real Medicare beneficiaries. 
