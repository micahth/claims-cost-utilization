import csv
import re
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.build_tableau_dashboard import VIEWS


ROOT = Path(__file__).resolve().parents[1]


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


def test_dashboard_connections_and_sheets_reference_existing_data():
    workbook = ET.parse(ROOT / "claims_dashboard.twb").getroot()
    sources = workbook.find("datasources")
    sheets = workbook.find("worksheets")
    assert sources is not None and sheets is not None
    for source in sources:
        connection = source.find("./connection/named-connections/named-connection/connection")
        relation = source.find("./connection/relation")
        assert connection is not None and relation is not None
        path = ROOT / connection.attrib["directory"] / connection.attrib["filename"]
        with path.open(newline="", encoding="utf-8") as data:
            headers = next(csv.reader(data))
        assert [c.attrib["name"] for c in relation.find("columns")] == headers
        assert any(s.find("./table/view/datasources/datasource").attrib["name"] == source.attrib["name"]
                   for s in sheets)

    names = {sheet.attrib["name"] for sheet in sheets}
    dashboard = workbook.find("./dashboards/dashboard")
    assert dashboard is not None
    zones = {zone.attrib["name"] for zone in dashboard.findall(".//zone") if "name" in zone.attrib}
    assert len(names) == 5
    assert zones == names


def test_chart_grains_have_one_numeric_measure_per_dimension():
    for _, filename, dimension, measure, _, measure_type, *_ in VIEWS:
        with (ROOT / "output" / filename).open(newline="", encoding="utf-8") as data:
            rows = list(csv.DictReader(data))
        assert rows
        assert len({row[dimension] for row in rows}) == len(rows)
        for row in rows:
            assert row[dimension]
            (int if measure_type == "integer" else float)(row[measure])
