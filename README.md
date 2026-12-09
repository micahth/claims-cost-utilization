# Claims Cost & Utilization Analysis (CMS DE-SynPUF)

> **Dashboard:** [Explore the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/micah.holmquist3093/viz/claims_dashboard/Dashboard1?publish=yes).

## Key findings

1. **PMPM rose 7% from 2008 to 2009** ($355.60 to $380.39). 2010 is excluded from the trend because its data is incomplete.
2. **Chronic conditions drive cost:** 66.5% of member-years have one and account for 97.3% of cost (PMPM $466 vs. $26, about 18x).
3. **High cost is episodic:** the top 1% of members take 13.7-17.7% of cost, but only 4-8% stay top-1% the next year.
4. **30-day readmission rate is 10.2%** (6,767 of 66,460 index stays), spread evenly across the four weekly windows.

_2010 figures are understated (incomplete claims) and are not comparable with 2008-2009; see Caveats._


SQL analysis of Medicare claims from the free synthetic [CMS DE-SynPUF](https://www.cms.gov/data-research/statistics-trends-and-reports/medicare-claims-synthetic-public-use-files) dataset (Sample 1, 2008-2010; ~116K members, 66.8K inpatient and 790.8K outpatient claims). Written in DuckDB SQL (window functions, self-joins, `ROLLUP`, `FILTER`).

```bash
python -m pip install -r requirements.txt
python scripts/download_data.py   # -> data/raw/
python scripts/run_analysis.py    # runs sql/*.sql, writes output/*.csv
python -m pytest
```

## Tableau dashboard

**[Explore the interactive dashboard on Tableau Public](https://public.tableau.com/app/profile/micah.holmquist3093/viz/claims_dashboard/Dashboard1?publish=yes).**

![Tableau Public screenshot of the claims cost and utilization dashboard](images/tableau-dashboard.png)

The dashboard includes national PMPM, high-cost share, readmission timing,
diagnosis spend, and 2010 chronic-condition cost views. It uses synthetic data;
the 2010 claims history is incomplete and readmission trends are artifacts.
The published dashboard was built in Tableau using the aggregate CSVs in
`output/`. Rerunning the analysis refreshes those CSVs, but not the published
dashboard.

`claims_dashboard.twbx` is a packaged copy of the published dashboard with
embedded data extracts. Open it in Tableau Public or Tableau Desktop 2026.3.2
or later. The extracts are a snapshot and do not automatically refresh when
the CSVs change.

The generated `claims_dashboard.twb` is a separate legacy workbook and
currently fails to open in Tableau. Its generator is
`scripts/build_tableau_dashboard.py`.
For local schema validation, download the 2026.1 XSD from
[Tableau's schema repository](https://github.com/tableau/tableau-document-schemas/tree/b01c07d0192c2d5ad67e8c48dd3b29b1be5e52f0/schemas/2026_1)
and run `python scripts/validate_tableau_schema.py claims_dashboard.twb path/to/twb_2026.1.0.xsd`
with libxml2 installed. Set `TABLEAU_SCHEMA` to that XSD path when running
pytest to include the schema tests. The validator supplies missing namespace
import declarations required by libxml2; the schema validates structure, not
whether Tableau can open or render the workbook.

| File | Question |
|---|---|
| `sql/01_load.sql` | Typed tables, SSA state lookup, surrogate claim keys |
| `sql/02_pmpm_by_year_state.sql` | PMPM by year and state |
| `sql/03_top_diagnoses.sql` | Top 10 diagnoses by spend |
| `sql/04_high_cost_claimants.sql` | Top 1% of members, share of cost, persistence |
| `sql/05_readmissions.sql` | 30-day readmissions (self-join + date windows) |
| `sql/06_chronic_vs_non_chronic.sql` | Chronic vs. non-chronic cost |

## Key definitions
- **Cost** = Medicare paid (`MEDREIMB_IP + OP + CAR`) from the beneficiary summary. It includes carrier (physician) spend, and its inpatient total reconciles to within ~2% of the sum of inpatient claims.
- **PMPM** = total paid / total member months (Part A coverage months); a ratio of sums, not an average of ratios.
- **Diagnosis spend** attributes each claim's payment to its primary diagnosis only (no double counting).
- **Chronic** = at least one of the 11 CMS chronic-condition flags in that year.
- **Readmission** = same-member inpatient admission 1-30 days after an index discharge. Day 0 is treated as a transfer, and index discharges are limited to those with a full 30-day follow-up window.

## Results

**1. PMPM** (all members): 2008 **$355.60**, 2009 **$380.39** (+7%), 2010 **$224.46\*** (\*incomplete data, understated, not comparable; excluded from the headline trend. The apparent 41% drop is an artifact, see caveats). By state (states with ≥500 members), 2009 ranges from NE $471 / IN $455 / MD $447 at the top to OR $250 / RI $236 at the bottom, about 1.2x the national figure at the top. Full table: `output/02_pmpm_by_year_state_2b.csv`.

**2. Top 10 diagnoses** (primary dx, IP+OP claims; top 10 = 19.5% of spend):
1. V57.89 rehabilitation care (3.4%)
2. Septicemia (2.9%)
3. Coronary atherosclerosis (2.8%)
4. Pneumonia (2.0%)
5. Subendocardial MI (1.7%)
6. Acute respiratory failure (1.7%)
7. Localized osteoarthrosis (1.5%)
8. Heart failure (1.3%)
9. COPD w/ acute exacerbation (1.2%)
10. Aspiration pneumonitis (1.0%)

Spend concentrates in inpatient stays (about 99% of each).

**3. High-cost claimants:** the top 1% of members account for **17.7% / 13.7% / 16.6%** of cost in 2008 / 2009 / 2010. The top 10% account for 55-65%. Top-1% members average 4.5-7.1 chronic conditions vs. about 2 for everyone else, and 85-91% of their cost is inpatient. Persistence is low: only 8.4% (2008→2009) and 4.0% (2009→2010) of top-1% members are top-1% again the next year, so high cost is episodic and hard to target.

**4. 30-day readmission rate: 10.2%** (6,767 of 66,460 index stays). Readmitted stays are spread evenly across the four weekly windows (1-7 days: 1,955; 22-30 days: 1,647) and average about $10K each. The next-admission-only `LEAD()` sensitivity check gives 9.7% (a lower bound).

**5. Chronic vs. non-chronic:** 66.5% of member-years have a chronic condition and account for **97.3%** of cost, with PMPM **$466 vs. $26** (about 18x), median $2,250 vs. $0 per year. Cost rises steadily with condition count: $33 PMPM at 0 conditions, $143 at 1, $321 at 3, $725 at 6+ (2010). Chronic kidney disease (4.2x), COPD (3.2x), and stroke/TIA (2.9x) carry the largest per-condition cost multiples (2010).

## Caveats
- **2010 is incomplete.** Claim volume tapers through 2010 (324 inpatient discharges in Dec-2010 vs. about 2,400 per month in 2008), so 2010 PMPM and cost shares are understated. Compare 2008-2009 for trend.
- **Readmission rate decays over time** (15.5% for 2008 discharges, 7.6% for 2009, 4.3% for 2010). That is not a real clinical trend; it reflects how SynPUF generates claim histories. The pooled 10.2% is below typical Medicare rates (about 15-19%), which is expected for synthetic data.
- **The source CSVs are lossy.** `CLM_ID` is in scientific notation (99 distinct values), so surrogate keys are used. ICD-9 codes have lost their leading zeros (`389` = `0389` septicemia), and birth dates are mangled, so no age analysis is done.
- **Synthetic data:** use it to demonstrate method, not to draw conclusions about real populations. The carrier claims file is not loaded; physician spend is only captured at member level via the summary file.
