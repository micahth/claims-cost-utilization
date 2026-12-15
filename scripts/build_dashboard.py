"""Build the portable dashboard from the checked-in analysis outputs."""

import csv
import html
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def read(name):
    with (ROOT / "output" / name).open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


def bars(rows, label, value, format_value):
    maximum = max(float(row[value]) for row in rows)
    return "\n".join(
        '<div class="bar-row"><div class="bar-label">{}</div>'
        '<div class="bar-track"><div class="bar" style="width:{:.2f}%"></div></div>'
        '<div class="bar-value">{}</div></div>'.format(
            html.escape(row[label]),
            100 * float(row[value]) / maximum,
            html.escape(format_value(float(row[value]))),
        )
        for row in rows
    )


def build():
    pmpm = [r for r in read("02_pmpm_by_year_state_2a.csv") if r["yr"] in ("2008", "2009")]
    share = [r for r in read("04_high_cost_claimants_4a.csv") if r["yr"] in ("2008", "2009")]
    timing = read("05_readmissions_5b.csv")
    diagnoses = sorted(read("03_top_diagnoses_1.csv"), key=lambda r: float(r["total_paid"]), reverse=True)
    chronic = read("06_chronic_vs_non_chronic_6c.csv")
    pooled = next(r for r in read("05_readmissions_5a.csv") if r["discharge_year"] == "ALL")
    pmpm_2008 = next(r for r in pmpm if r["yr"] == "2008")
    pmpm_2009 = next(r for r in pmpm if r["yr"] == "2009")
    growth = 100 * (float(pmpm_2009["pmpm"]) / float(pmpm_2008["pmpm"]) - 1)
    share_2009 = next(r for r in share if r["yr"] == "2009")
    dollar = lambda n: f"${n:,.2f}"
    percent = lambda n: f"{n:.1f}%"
    return """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Claims cost and utilization | DE-SynPUF</title>
<style>
:root {{ color-scheme: light; font-family: system-ui, sans-serif; color: #17283a; background: #f3f6f9; }}
* {{ box-sizing: border-box; }} body {{ margin: 0; }} main {{ max-width: 1250px; margin: auto; padding: 32px 24px 48px; }}
h1 {{ font-size: clamp(1.7rem, 3vw, 2.5rem); margin: 0 0 8px; }} h2 {{ font-size: 1.18rem; margin: 0 0 8px; }}
p {{ line-height: 1.5; }} .eyebrow {{ color: #176557; font-weight: 700; letter-spacing: .08em; text-transform: uppercase; }}
.intro, .note {{ color: #46596a; }} .banner {{ background: #fff3d4; border-left: 4px solid #ad7300; padding: 12px 16px; }}
.kpis, .grid {{ display: grid; gap: 16px; }} .kpis {{ grid-template-columns: repeat(3, 1fr); margin: 22px 0; }}
.grid {{ grid-template-columns: repeat(2, minmax(0, 1fr)); }} .card {{ background: white; border: 1px solid #dce5eb; border-radius: 10px; padding: 20px; }}
.kpi-label {{ font-weight: 650; color: #46596a; }} .kpi-value {{ font-size: 2rem; font-weight: 750; color: #145d77; margin: 5px 0; }}
.note {{ font-size: .88rem; margin: 0 0 18px; }} .bar-row {{ display: grid; grid-template-columns: minmax(85px, 1fr) minmax(80px, 2fr) 78px; align-items: center; gap: 10px; margin: 11px 0; }}
.bar-label {{ overflow-wrap: anywhere; }} .bar-track {{ height: 17px; background: #edf2f5; border-radius: 3px; }}
.bar {{ height: 100%; background: #287c91; border-radius: 3px; }} .bar-value {{ text-align: right; font-variant-numeric: tabular-nums; }}
.wide {{ grid-column: 1 / -1; }} .wide .bar-row {{ grid-template-columns: minmax(220px, 2fr) minmax(100px, 3fr) 90px; }}
.axis {{ display: flex; justify-content: space-between; font-weight: 650; font-size: .85rem; color: #46596a; }}
a {{ color: #125b76; }} footer {{ margin-top: 24px; color: #46596a; font-size: .9rem; }}
@media (max-width: 700px) {{ main {{ padding: 20px 14px; }} .kpis, .grid {{ grid-template-columns: 1fr; }}
.wide {{ grid-column: auto; }} .wide .bar-row {{ grid-template-columns: minmax(0, 1fr) 70px; }}
.wide .bar-label {{ grid-column: 1 / -1; }} }}
</style></head><body><main>
<div class="eyebrow">CMS DE-SynPUF · Sample 1</div>
<h1>Claims cost and utilization</h1>
<p class="intro">A descriptive snapshot of synthetic Medicare claims, not evidence about real beneficiaries.</p>
<p class="banner"><strong>Interpret with care:</strong> 2010 claims are incomplete. Readmission timing and high-cost persistence may reflect synthesis rather than clinical patterns. Chronic flags are claims-derived.</p>
<section class="kpis" aria-label="Key metrics">
<div class="card"><div class="kpi-label">PMPM · 2009</div><div class="kpi-value">{pmpm_kpi}</div><div class="note">Inpatient paid per Part A month plus outpatient and physician paid per Part B month</div></div>
<div class="card"><div class="kpi-label">30-day readmission rate · pooled</div><div class="kpi-value">{readmit_kpi}</div><div class="note">2008–2010; includes partial 2010</div></div>
<div class="card"><div class="kpi-label">Top 1% cost share · 2009</div><div class="kpi-value">{share_kpi}</div><div class="note">Share of annual beneficiary-summary spending</div></div>
</section>
<div class="grid">
<section class="card"><h2>PMPM rose {growth:.0f}% from 2008 to 2009</h2><p class="note">2010 excluded: incomplete claims.</p><div class="axis"><span>Year</span><span>PMPM</span></div>{pmpm_bars}</section>
<section class="card"><h2>The top 1% accounted for 14–18% of annual spending</h2><p class="note">Complete years only; shares are rounded.</p><div class="axis"><span>Year</span><span>Share of annual cost</span></div>{share_bars}</section>
<section class="card"><h2>Readmissions per day decline after the first week</h2><p class="note">First readmission per index stay; pooled 2008–2010 includes partial 2010. The final window is 9 days, not 7.</p><div class="axis"><span>Days after discharge</span><span>Readmissions per day</span></div>{timing_bars}</section>
<section class="card"><h2>PMPM rises with chronic-condition count</h2><p class="note">2009, the last complete year; flags are claims-derived, so the zero-condition comparison is partly mechanical.</p><div class="axis"><span>Condition count</span><span>PMPM</span></div>{chronic_bars}</section>
<section class="card wide"><h2>Rehabilitation care leads diagnosis-attributed spending</h2><p class="note">Primary diagnosis only; inpatient and outpatient claims pooled across 2008–2010, including partial 2010.</p><div class="axis"><span>Primary diagnosis</span><span>Total paid</span></div>{diagnosis_bars}</section>
</div>
<footer>Source: checked-in analysis outputs. See <a href="https://github.com/micahth/claims-cost-utilization#readme">README</a> for definitions, limitations, and real-claims next steps. Rebuild with <code>python scripts/build_dashboard.py</code>.</footer>
</main></body></html>
""".format(
        growth=growth,
        pmpm_kpi=dollar(float(pmpm_2009["pmpm"])),
        readmit_kpi=f'{float(pooled["readmit_rate_pct"]):.1f}%',
        share_kpi=percent(float(share_2009["top1pct_share_pct"])),
        pmpm_bars=bars(pmpm, "yr", "pmpm", dollar),
        share_bars=bars(share, "yr", "top1pct_share_pct", percent),
        timing_bars=bars(timing, "window", "readmissions_per_day", lambda n: f"{n:.1f}"),
        chronic_bars=bars(chronic, "chronic_conditions", "pmpm", dollar),
        diagnosis_bars=bars(diagnoses, "description", "total_paid", lambda n: f"${n / 1_000_000:,.2f}M"),
    )


if __name__ == "__main__":
    (ROOT / "dashboard.html").write_text(build(), encoding="utf-8")
