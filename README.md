# Medicare claims costs and utilization, 2008–2010

## Question

How do Medicare spending, chronic-condition burden, high-cost-member
concentration, and readmissions vary in CMS's synthetic claims sample—and what
can these records reliably tell us?

**Scope:** Diagnosis rankings include inpatient and outpatient claims only;
physician (carrier) claims are not loaded. The published dashboard linked
below remains a legacy snapshot; the packaged workbook has local updates.

## Four key findings

1. **PMPM rose 7% from 2008 to 2009.** It increased from $355.60 to $380.39.
   The incomplete 2010 figure ($224.46) is not comparable and is excluded
   from the trend.
2. **Chronic-condition burden strongly tracks cost in 2009.** PMPM was
   $1,055 for members with 6+ flags versus $27 with none (39×). Across the
   full three-year sample, 66.5% of
   member-years had at least one chronic condition and accounted for 97.3% of
   cost; PMPM was $466 versus $26 for member-years without a condition.
   Separately, the top 10 primary diagnoses account for 19.5% of
   diagnosis-attributed inpatient and outpatient spend.
3. **Costs are concentrated, but persistence is synthetic-data dependent.**
   The top 1% accounted for 13.7–17.7% of annual cost, yet only 8.4%
   (2008→2009) and 4.0% (2009→2010) remained in the top 1% the following
   year. DE-SynPUF's synthesis weakens within-member links over time; real
   claims often show substantially higher persistence.
4. **Readmissions are front-loaded but continue through day 30.** First
   readmissions average 279 per day in days 1–7, falling to 183 per day in
   days 22–30 (a nine-day window). The pooled 30-day rate is 10.2%
   (6,767 of 66,460 index stays),
   but it is illustrative only: synthetic claim timing makes the rate fall
   from year to year (see Limitations).

## What a health plan would do with this

These are synthetic records, so the recommendations show how a plan would act
on the same analysis run on its own claims.

1. **Consider chronic-condition burden alongside prior spending** when
   identifying members for care management. The 2009 condition-count analysis
   uses the more complete year. The low synthetic persistence is not evidence
   to discard prior spending; validate both signals on real longitudinal data.
2. **Follow up early and throughout the month after discharge.** Risk is
   front-loaded, but 4,812 of 6,767 first readmissions occur after day 7.
   Each readmission costs about $10K in this sample.
3. **Investigate potentially avoidable hospital stays.** Inpatient care is
   85–87% of top-1% members' cost in 2008–2009; not all stays are avoidable.

## Skills

Python, DuckDB SQL, pandas, claims data cleaning, window functions and
self-joins, healthcare cost and utilization analysis, automated testing, and
Tableau dashboard development.

## Reproduce

This project analyzes CMS DE-SynPUF Sample 1 (2008–2010): approximately 116K
members, 66.8K inpatient claims, and 790.8K outpatient claims. Install the
dependencies, download the source files, run the SQL pipeline, and run tests:

```bash
python -m pip install -r requirements.txt
python scripts/download_data.py   # downloads to data/raw/
python scripts/run_analysis.py    # runs sql/*.sql and writes output/*.csv
python -m pytest
```

The analysis is organized in `sql/`: table loading and data preparation,
PMPM by year and state, top diagnoses, high-cost claimants, readmissions, and
chronic versus non-chronic costs. The pipeline exports each query result to
`output/`. Key definitions:

- **Cost:** Medicare paid (`MEDREIMB_IP + OP + CAR`) from the beneficiary
  summary. Inpatient totals reconcile to within about 2% of inpatient claims.
- **PMPM:** total paid divided by Part A member months (a ratio of sums).
- **Diagnosis spend:** each claim's payment is attributed to its primary
  diagnosis only, using inpatient and outpatient claims; carrier claims are
  missing, so the ranking is not total diagnosis spend.
- **Chronic:** at least one of the 11 CMS chronic-condition flags in that year.
- **Readmission:** a same-member inpatient admission 1–30 days after discharge;
  day 0 is treated as a transfer, and index stays need a full 30-day follow-up.

### Next-year risk segmentation

`sql/07_next_year_segmentation.sql` groups linked 2008 members by their count
of chronic-condition flags and reports the share who enter the national 2009
top 1% of spending, plus lift against all linked members. Of 14,336 linked
members with 6+ flags, 525 (3.66%) entered the 2009 top 1%, a 3.59× lift over
the 1.02% linked-population rate. The 2009 ranking is computed before linkage;
both years require positive Part A coverage months. This descriptive
segmentation is not a validated prediction model. Synthesis weakens the
temporal signal, so validate on real longitudinal claims before use.

## Limitations

- **2010 claims are incomplete.** Inpatient discharges taper through the year
  (324 in December 2010 versus about 2,400 per month in 2008), understating
  2010 PMPM and cost shares. Use 2008–2009 for trends.
- **Readmission timing reflects synthetic data generation.** The rate declines
  from 15.5% for 2008 discharges to 4.3% for 2010; this is not a clinical
  trend. The pooled rate is below typical Medicare rates.
- **Year-to-year member links are weakened by synthesis.** In particular,
  low high-cost persistence and next-year segmentation performance should not
  be generalized; real claims usually exhibit much higher persistence.
- **The source CSVs are lossy.** Claim IDs are in scientific notation, ICD-9
  codes have lost leading zeros, and birth dates are mangled. Surrogate claim
  keys are used; no age analysis is performed.
- **These are synthetic records.** Use the results to demonstrate methods, not
  to draw conclusions about real Medicare populations. The carrier claims file
  is not loaded; physician spend is captured only in the beneficiary summary.
- **Published dashboard data is a legacy snapshot.** The published Tableau
  view remains unchanged. The packaged workbook has local changes, but
  rerunning analysis does not refresh the published dashboard.

## Dashboard and figures

**[Explore the legacy dashboard on Tableau Public](https://public.tableau.com/app/profile/micah.holmquist3093/viz/claims_dashboard/Dashboard1).**

The packaged `claims_dashboard.twbx` has revised titles, static national KPIs,
a wider diagnosis chart with descending sort, per-day readmission timing, a
2009 state PMPM view with a state filter, and a 2009 chronic-condition PMPM
chart. The state filter applies only to the state view; other charts are
national. The PMPM and top-spend trends still include 2010 and explicitly warn
that it is incomplete. Tableau rendering was unavailable here, so check the
filter, label truncation, and sort in Tableau Public or Desktop 2026.3.2 or
later. KPI values are static, not interactive tiles; refresh and republish the
public dashboard separately.
