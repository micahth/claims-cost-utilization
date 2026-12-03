import os
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

from scripts.validate_tableau_schema import validate


ROOT = Path(__file__).resolve().parents[1]
SCHEMA = os.environ.get("TABLEAU_SCHEMA")


@unittest.skipUnless(SCHEMA, "Set TABLEAU_SCHEMA to the Tableau 2026.1 XSD")
class TableauSchemaTest(unittest.TestCase):
    def test_workbook_validates(self):
        validate(ROOT / "claims_dashboard.twb", Path(SCHEMA))

    def test_schema_rejects_missing_version(self):
        tree = ET.parse(ROOT / "claims_dashboard.twb")
        del tree.getroot().attrib["version"]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.twb"
            tree.write(path, encoding="utf-8", xml_declaration=True)
            with self.assertRaises(ValueError):
                validate(path, Path(SCHEMA))
