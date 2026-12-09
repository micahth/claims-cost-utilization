import csv
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path



ROOT = Path(__file__).resolve().parents[1]

# (output CSV, dimension column, measure column, measure type) for each dashboard chart.
VIEWS = [
    ("02_pmpm_by_year_state_2a.csv", "yr", "pmpm", "real"),
    ("04_high_cost_claimants_4a.csv", "yr", "top1pct_share_pct", "real"),
    ("05_readmissions_5b.csv", "window", "readmissions", "integer"),
    ("03_top_diagnoses_1.csv", "description", "total_paid", "real"),
    ("06_chronic_vs_non_chronic_6c.csv", "chronic_conditions", "pmpm", "real"),
]


def test_packaged_dashboard_contains_its_extracts():
    with zipfile.ZipFile(ROOT / "claims_dashboard.twbx") as package:
        assert package.testzip() is None
        files = set(package.namelist())
        workbooks = [name for name in files if name.endswith(".twb")]
        assert len(workbooks) == 1
        content = package.read(workbooks[0])
        workbook = ET.fromstring(content)

        assert len(workbook.findall("./worksheets/worksheet")) == 5
        assert len(workbook.findall("./dashboards/dashboard")) == 1
        sources = workbook.findall("./datasources/datasource")
        assert len(sources) == 5
        for source in sources:
            extract = source.find("./extract")
            assert extract is not None and extract.get("enabled") == "true"
            connection = extract.find("./connection")
            assert connection is not None and connection.get("class") == "hyper"
            assert connection.get("dbname") in files

        assert not re.search(rb"(?i)[a-z]:[/\\]users[/\\]", content)
        assert not re.search(rb"WorkbookFingerprinting\.true\.\.\.[^=]*(?:machine|author)-id=", content)


def test_chart_grains_have_one_numeric_measure_per_dimension():
    for filename, dimension, measure, measure_type in VIEWS:
        with (ROOT / "output" / filename).open(newline="", encoding="utf-8") as data:
            rows = list(csv.DictReader(data))
        assert rows
        assert len({row[dimension] for row in rows}) == len(rows)
        for row in rows:
            assert row[dimension]
            (int if measure_type == "integer" else float)(row[measure])
