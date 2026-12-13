# Medicare claims costs and utilization, 2008–2010

## Question

How do Medicare spending, chronic-condition burden, high-cost-member
concentration, and readmissions vary in CMS's synthetic claims sample? Can
next year's high-cost members be predicted, and what can these records
reliably tell us?

## Five key findings

1. **PMPM rose 5% from 2008 to 2009.** It increased from $364.03 to $382.76.
   The incomplete 2010 figure ($227.44) is not comparable and is excluded
   from the trend. Part A (inpatient) PMPM fell slightly, from $196.90 to
   $193.64; Part B (outpatient and physician) PMPM rose 13%, from $167.13 to
   $189.13.
2. **PMPM rises with chronic-condition count.** In partial 2010 it ranges
   from $34 with no flagged conditions to $726 with six or more. This is
   descriptive, not causal: flags are claims-derived, so members without
   claims cannot acquire flags. The often-cited 97.3% cost share for flagged
   member-years is largely mechanical; the overall no-flag median cost is $0.
   The top 10 primary diagnoses account for 19.5% of claim spend.
3. **Costs are concentrated; persistence is uncertain.** The top 1% accounted
   for 13.7–17.7% of cost in 2008–2009. Only 8.3% (2008→2009) and 4.1%
   (2009→partial 2010) of top-1% members stayed in the top 1%. Another 0.7%
   and 1.0% died during the base year; no one else left. Among members still
   enrolled the next year, persistence is 8.4% and 4.1%. This low persistence
   is a likely synthetic-data artifact, not evidence that high costs are
   episodic.
4. **Readmissions are most frequent per day in the first week.** First
   readmissions average 279.3, 243.6, 208.6 and 183.0 per day in days 1–7,
   8–14, 15–21 and 22–30, respectively. The last window has nine days, so
   the first week is about 53% busier per day. Still, 71.1% occur after day 7.
   The pooled 30-day rate is 10.2% (6,767 of 66,460 index stays), including
   partial 2010; synthetic timing makes it illustrative only.
5. **A model beats last year's spending, but not by much in absolute terms.**
   Trained on 2008→2009 and tested on 2009→2010, gradient boosting flags 1%
   of members; 11.5% of them land in the next year's top 1%. Ranking by
   prior-year cost alone gets 4.0%. ROC AUC is 0.75 versus 0.71. Physician
   spending, total spending and inpatient days carry the most signal.
   SynPUF's weak links across years cap what any model can do here.

## What a health plan would do with this

These are synthetic records, so the recommendations show how a plan would act
on the same analysis run on its own claims.

1. **Consider both chronic-condition burden and prior spending** when
   targeting care management, and validate their predictive value on real
   claims. The synthetic 4–8% persistence figures do not justify discounting
   last year's spend. The predictive model here shows the method; refit it
   on real claims before using it to pick members.
2. **Investigate kidney disease, ischemic heart disease and COPD.** These
   conditions carry the largest unadjusted cost multiples in partial 2010
   (4.1x, 3.2x and 3.1x); claims-derived flags and overlapping conditions
   limit comparisons.
3. **Follow up for the full month after discharge.** Because readmissions are
   concentrated early but 71% occur after day 7, a single early follow-up
   would not cover the whole risk window. Mean readmission payment is about
   $10K, not necessarily avoidable cost.
4. **Investigate hospital spending.** Inpatient care is 85–87% of top-1%
   members' cost in 2008–2009; this does not establish avoidability.

## Skills

Python, DuckDB SQL, pandas, scikit-learn, claims data cleaning, window
functions and self-joins, healthcare cost and utilization analysis, predictive
modeling, automated testing, and Tableau dashboard development.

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
chronic versus non-chronic costs, and model features. The pipeline exports
each query result to `output/`. Key definitions:

- **Cost:** Medicare paid (`MEDREIMB_IP + OP + CAR`) from the beneficiary
  summary. Inpatient totals reconcile to within about 2% of inpatient claims.
- **PMPM:** each piece of spending over months of the coverage that pays for
  it: inpatient paid over Part A months, plus outpatient and physician paid
  over Part B months. Each piece is a ratio of sums. A member-year counts if
  it has any Part A or B months. Spend in a year with no months of the
  matching coverage is left out (under 0.5% of dollars).
- **Diagnosis spend:** each claim's payment is attributed to its primary
  diagnosis only.
- **Chronic:** at least one of the 11 CMS chronic-condition flags in that year.
- **Readmission:** a same-member inpatient admission 1–30 days after discharge;
  day 0 is treated as a transfer, and index stays need a full 30-day follow-up.
- **High-cost model:** predicts top-1% membership in year N+1 from year N
  costs, coverage months, chronic flags, ESRD, and inpatient and outpatient
  use. Race and sex are not used. Members with no enrolled row in N+1 are left
  out and counted in `output/07_high_cost_model_excluded.csv`. Metrics compare
  logistic regression and gradient boosting with two simple baselines.

## Limitations

- **2010 claims are incomplete.** Inpatient discharges taper through the year
  (324 in December 2010 versus about 2,400 per month in 2008), understating
  2010 PMPM and cost shares. Use 2008–2009 for trends.
- **Readmission timing reflects synthetic data generation.** The rate declines
  from 15.5% for 2008 discharges to 4.3% for 2010; this is not a clinical
  trend. The pooled rate is below typical Medicare rates.
- **High-cost persistence is likely distorted by synthesis.** SynPUF weakens
  within-person relationships across years; both 4–8% estimates are suspect,
  especially the transition into partial 2010. Real-claims studies find
  substantially more persistence, though definitions differ: one
  [Medicare study](https://pubmed.ncbi.nlm.nih.gov/30615516/) found 28.1% of
  the top 10% remained there for *both* subsequent years, not the top-1%
  one-year measure used here. CMS cautions that
  [DE-SynPUF has limited inferential value](https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files/cms-2008-2010-data-entrepreneurs-synthetic-public-use-file-de-synpuf).
- **The predictive model inherits the same weakness.** Its test year is
  partial 2010, and synthesis blurs the link between a member's years. Treat
  its scores as a method demo. [Synthea](https://github.com/synthetichealth/synthea)
  simulates each patient's history as one record, so it would keep those
  links and is a better test bed for this model.
- **Chronic-condition comparisons are circular.** CMS flags are based on
  claims; members without claims cannot have a flag. Their inclusion in the
  no-condition group inflates the apparent contrast. Condition-count
  gradients remain descriptive, and comorbidity is not adjusted for.
- **The source CSVs are lossy.** Claim IDs are in scientific notation, ICD-9
  codes have lost leading zeros, and birth dates are mangled. Surrogate claim
  keys are used; no age analysis is performed.
- **These are synthetic records.** Use the results to demonstrate methods, not
  to draw conclusions about real Medicare populations. The carrier claims file
  is not loaded; physician spend is captured only in the beneficiary summary.
- **Dashboard data is a snapshot.** Rebuild `dashboard.html` after refreshing
  CSV outputs. The historical Tableau Public dashboard and packaged workbook
  are not refreshed by this pipeline and retain the old, misleading charts.

With real claims, risk-adjust comparisons for age, comorbidity and coverage,
apply a validated planned-readmission exclusion and enrollment/follow-up
criteria, and load the carrier claims file for physician-level diagnoses,
services and costs. Beneficiary-summary carrier totals alone cannot support
that detail.

## Dashboard and figures

Open **`dashboard.html`** locally for the current, portable dashboard. It
shows complete-year PMPM and top-1% shares, daily readmission counts, diagnosis
spend, and a clearly labeled partial-2010 chronic-condition gradient.

`claims_dashboard.twbx`, the screenshot, and the
[Tableau Public dashboard](https://public.tableau.com/app/profile/micah.holmquist3093/viz/claims_dashboard/Dashboard1)
are historical snapshots and have **not** been updated; do not use them for
the current interpretation.
