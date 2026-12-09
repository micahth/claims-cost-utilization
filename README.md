# Medicare claims costs and utilization, 2008–2010

## Question

How do Medicare spending, chronic-condition burden, high-cost-member
concentration, and readmissions vary in CMS's synthetic claims sample—and what
can these records reliably tell us?

## Four key findings

1. **PMPM rose 7% from 2008 to 2009.** It increased from $355.60 to $380.39.
   The incomplete 2010 figure ($224.46) is not comparable and is excluded
   from the trend.
2. **Chronic conditions account for nearly all measured costs.** 66.5% of
   member-years had at least one chronic condition and accounted for 97.3% of
   cost; PMPM was $466 versus $26 for member-years without a condition.
   Separately, the top 10 primary diagnoses account for 19.5% of claim spend.
3. **Costs are concentrated, but high-cost status is episodic.** The top 1%
   accounted for 13.7–17.7% of annual cost, yet only 8.4% (2008→2009) and
   4.0% (2009→2010) remained in the top 1% the following year.
4. **The 30-day readmission rate was 10.2%.** That represents 6,767 of 66,460
   index stays; counting only the next admission gives a 9.7% sensitivity
   estimate.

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
  diagnosis only.
- **Chronic:** at least one of the 11 CMS chronic-condition flags in that year.
- **Readmission:** a same-member inpatient admission 1–30 days after discharge;
  day 0 is treated as a transfer, and index stays need a full 30-day follow-up.

## Limitations

- **2010 claims are incomplete.** Inpatient discharges taper through the year
  (324 in December 2010 versus about 2,400 per month in 2008), understating
  2010 PMPM and cost shares. Use 2008–2009 for trends.
- **Readmission timing reflects synthetic data generation.** The rate declines
  from 15.5% for 2008 discharges to 4.3% for 2010; this is not a clinical
  trend. The pooled rate is below typical Medicare rates.
- **The source CSVs are lossy.** Claim IDs are in scientific notation, ICD-9
  codes have lost leading zeros, and birth dates are mangled. Surrogate claim
  keys are used; no age analysis is performed.
- **These are synthetic records.** Use the results to demonstrate methods, not
  to draw conclusions about real Medicare populations. The carrier claims file
  is not loaded; physician spend is captured only in the beneficiary summary.
- **Dashboard data is a snapshot.** Rerunning the analysis refreshes local CSV
  outputs but does not refresh the published Tableau dashboard or embedded
  workbook extracts.

## Dashboard and figures

**[Explore the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/micah.holmquist3093/viz/claims_dashboard/Dashboard1?publish=yes).**

![Tableau Public screenshot of the claims cost and utilization dashboard](images/tableau-dashboard.png)

The dashboard includes national PMPM, high-cost share, readmission timing,
diagnosis spend, and 2010 chronic-condition cost views. `claims_dashboard.twbx`
is a packaged copy of the published dashboard with embedded extracts; open it
in Tableau Public or Tableau Desktop 2026.3.2 or later. The generated
`claims_dashboard.twb` is a separate legacy workbook and currently fails to
open; its generator is `scripts/build_tableau_dashboard.py`.
