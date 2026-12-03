import csv
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.build_tableau_dashboard import VIEWS


ROOT = Path(__file__).resolve().parents[1]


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
