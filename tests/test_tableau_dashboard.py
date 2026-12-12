import csv
import io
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

        assert len(workbook.findall("./worksheets/worksheet")) == 6
        assert len(workbook.findall("./dashboards/dashboard")) == 1
        sources = workbook.findall("./datasources/datasource")
        assert len(sources) == 6
        extracted = [source for source in sources if source.find("./extract") is not None]
        assert len(extracted) == 4
        for source in extracted:
            extract = source.find("./extract")
            assert extract is not None and extract.get("enabled") == "true"
            connection = extract.find("./connection")
            assert connection is not None and connection.get("class") == "hyper"
            assert connection.get("dbname") in files
        assert "Data/state_pmpm_2009.csv" in files
        assert "Data/06_chronic_vs_non_chronic_6c.csv" in files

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


def test_dashboard_discloses_snapshot_and_uses_readable_labels():
    with zipfile.ZipFile(ROOT / "claims_dashboard.twbx") as package:
        workbook_name = next(name for name in package.namelist() if name.endswith(".twb"))
        workbook = ET.fromstring(package.read(workbook_name))
        states = list(csv.DictReader(io.StringIO(package.read("Data/state_pmpm_2009.csv").decode())))
        chronic_rows = list(csv.DictReader(io.StringIO(
            package.read("Data/06_chronic_vs_non_chronic_6c.csv").decode()
        )))

    dashboard = workbook.find("./dashboards/dashboard")
    title = "".join(dashboard.find("./layout-options/title/formatted-text").itertext())
    assert "$380.39" in title and "13.7%" in title and "10.2%" in title
    assert "2010 is incomplete" in title and "Physician claims are excluded" in title
    sheets = {sheet.get("name"): sheet for sheet in workbook.findall("./worksheets/worksheet")}
    state_title = "".join(sheets["Sheet 5"].find("./layout-options/title").itertext())
    assert "2009 PMPM by state" in state_title
    assert sheets["Sheet 5"].find("./table/view/filter") is not None
    assert dashboard.find(".//zone[@type-v2='filter'][@name='Sheet 5']") is not None
    with (ROOT / "output" / "02_pmpm_by_year_state_2b.csv").open(newline="") as file:
        expected = [row for row in csv.DictReader(file) if row["yr"] == "2009"]
    assert [(r["state"], r["pmpm"]) for r in states] == [
        (r["state"], r["pmpm"]) for r in expected
    ]
    timing = sheets["Sheet 3"].find(".//column[@name='[Readmissions per day]']/calculation")
    assert "/ 9.0" in timing.get("formula") and "/ 7.0" in timing.get("formula")
    assert "[sum:Readmissions per day:qk]" in sheets["Sheet 3"].find("./table/rows").text
    chronic_title = "".join(sheets["Sheet 6"].find("./layout-options/title").itertext())
    assert "2009" in chronic_title and "39×" in chronic_title
    assert {row["chronic_conditions"] for row in chronic_rows} == {"0", "1", "2", "3", "4", "5", "6+"}
    assert {row["pmpm"] for row in chronic_rows if row["chronic_conditions"] == "6+"} == {"1055.17"}
    chronic_source = next(source for source in workbook.findall("./datasources/datasource")
                          if source.get("caption") == "06_chronic_vs_non_chronic_6c")
    assert chronic_source.find("./extract") is None
    captions = {column.get("caption") for column in sheets["Sheet 1"].iter("column")}
    assert "Year" in captions
    assert "Medicare paid per member per month ($)" in captions
    diagnosis = sheets["Sheet 4"].find("./table/view/sort")
    assert diagnosis.get("direction") == "DESC"
    assert diagnosis.find("./sort-by-field").get("column") == "[total_paid]"
    zone = dashboard.find("./zones/zone/zone/zone/zone[@name='Sheet 4']")
    assert zone.get("w") == "99034"
