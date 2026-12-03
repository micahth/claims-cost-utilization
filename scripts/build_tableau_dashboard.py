"""Generate the Tableau workbook from the committed aggregate CSV schemas."""

import csv
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "claims_dashboard.twb"

# Each CSV is already aggregated at the dimension's grain; do not sum rates
# across years or across diagnoses.
VIEWS = [
    ("National PMPM by year", "02_pmpm_by_year_state_2a.csv", "yr", "pmpm",
     "integer", "real", "Bar", "Year", "PMPM ($)"),
    ("Top 1% share of annual cost", "04_high_cost_claimants_4a.csv", "yr",
     "top1pct_share_pct", "integer", "real", "Bar", "Year", "Share of cost (%)"),
    ("First readmissions by window", "05_readmissions_5b.csv", "window",
     "readmissions", "string", "integer", "Bar", "Days after discharge",
     "Readmissions"),
    ("Top diagnoses by paid amount", "03_top_diagnoses_1.csv", "description",
     "total_paid", "string", "real", "Bar", "Primary diagnosis",
     "Paid amount ($)"),
    ("2010 PMPM by condition count", "06_chronic_vs_non_chronic_6c.csv",
     "chronic_conditions", "pmpm", "string", "real", "Bar",
     "Chronic conditions", "PMPM ($)"),
]


def child(parent, tag, **attributes):
    return ET.SubElement(parent, tag, {key.replace("_", "-"): str(value)
                                       for key, value in attributes.items()})


def column(parent, name, datatype, dimension, caption=None):
    attrs = {
        "name": f"[{name}]",
        "datatype": datatype,
        "role": "dimension" if dimension else "measure",
        "type": "nominal" if dimension else "quantitative",
    }
    if caption:
        attrs["caption"] = caption
    return ET.SubElement(parent, "column", attrs)


def instance(parent, name, dimension):
    prefix, suffix = ("none", "nk") if dimension else ("sum", "qk")
    field = f"[{prefix}:{name}:{suffix}]"
    child(parent, "column-instance", column=f"[{name}]",
          derivation="None" if dimension else "Sum", name=field, pivot="key",
          type="nominal" if dimension else "quantitative")
    return field


def identifier(parent, name):
    child(parent, "simple-id", uuid="{" + str(uuid.uuid5(uuid.NAMESPACE_URL, name)).upper() + "}")


def build():
    root = ET.Element("workbook", {
        "original-version": "26.1", "version": "26.1",
        "source-build": "2026.1.0 (20261.26.0211.1127)",
        "source-platform": "win",
        "xmlns:user": "http://www.tableausoftware.com/xml/user",
    })
    child(child(root, "document-format-change-manifest"), "ManifestByVersion")
    sources = child(root, "datasources")
    sheets = child(root, "worksheets")
    for index, (title, filename, dim, measure, dim_type, measure_type, mark,
                dim_label, measure_label) in enumerate(VIEWS, 1):
        source_id = f"federated.claims{index}"
        connection_id = f"textscan.claims{index}"
        source = child(sources, "datasource", caption=title, inline="true",
                       name=source_id, version="26.1")
        connection = child(source, "connection", **{"class": "federated"})
        named = child(child(connection, "named-connections"), "named-connection",
                      caption=filename, name=connection_id)
        child(named, "connection", **{"class": "textscan", "directory": "./output",
                                     "filename": filename, "server": "", "password": ""})
        relation = child(connection, "relation", connection=connection_id,
                         name=filename, table=f"[{Path(filename).stem}#csv]", type="table")
        columns = child(relation, "columns", character_set="UTF-8", header="yes",
                        locale="en_US", separator=",")
        with (ROOT / "output" / filename).open(newline="", encoding="utf-8") as data:
            headers = next(csv.reader(data))
        for ordinal, name in enumerate(headers):
            datatype = dim_type if name == dim else measure_type if name == measure else "string"
            child(columns, "column", datatype=datatype, name=name, ordinal=ordinal)
        metadata = child(connection, "metadata-records")
        for ordinal, (name, datatype) in enumerate((name, dim_type if name == dim
                                                      else measure_type if name == measure
                                                      else "string") for name in headers):
            record = child(metadata, "metadata-record", **{"class": "column"})
            for tag, value in (("remote-name", name),
                               ("remote-type", {"string": 129, "integer": 3, "real": 5}[datatype]),
                               ("local-name", f"[{name}]"), ("parent-name", f"[{filename}]"),
                               ("remote-alias", name), ("ordinal", ordinal),
                               ("local-type", datatype),
                               ("aggregation", "Count" if datatype == "string" else "Sum"),
                               ("contains-null", "true")):
                child(record, tag).text = str(value)
        column(source, dim, dim_type, True, dim_label)
        column(source, measure, measure_type, False, measure_label)

        sheet = child(sheets, "worksheet", name=title)
        layout = child(sheet, "layout-options")
        child(child(child(layout, "title"), "formatted-text"), "run").text = title
        table = child(sheet, "table")
        view = child(table, "view")
        child(child(view, "datasources"), "datasource", caption=title, name=source_id)
        dependencies = child(view, "datasource-dependencies", datasource=source_id)
        column(dependencies, dim, dim_type, True, dim_label)
        column(dependencies, measure, measure_type, False, measure_label)
        dim_instance = instance(dependencies, dim, True)
        measure_instance = instance(dependencies, measure, False)
        child(view, "aggregation", value="true")
        child(table, "style")
        pane = child(child(table, "panes"), "pane", id="1")
        child(child(pane, "view"), "breakdown", value="auto")
        child(pane, "mark", **{"class": mark})
        # Horizontal bars make diagnosis names legible; other views use vertical bars.
        horizontal = dim == "description"
        child(table, "rows").text = f"[{source_id}].{dim_instance if horizontal else measure_instance}"
        child(table, "cols").text = f"[{source_id}].{measure_instance if horizontal else dim_instance}"
        identifier(sheet, title)

    dashboards = child(root, "dashboards")
    dashboard = child(dashboards, "dashboard", name="Claims cost and utilization")
    child(dashboard, "size", maxheight="1000", maxwidth="1400",
          minheight="1000", minwidth="1400", sizing_mode="fixed")
    zones = child(dashboard, "zones")
    container = child(zones, "zone", h="100000", id="1", type_v2="layout-basic",
                      w="100000", x="0", y="0")
    headline = child(container, "zone", h="9000", id="2", type_v2="text",
                     w="100000", x="0", y="0")
    text = child(headline, "formatted-text")
    child(text, "run", bold="true", fontsize="16").text = "Claims cost and utilization | CMS DE-SynPUF"
    child(text, "run").text = ("\nSynthetic data, Sample 1. 2010 claims are incomplete; "
                               "readmission trends reflect synthetic data generation.")
    positions = [
        (0, 9000, 33333, 33000),
        (33333, 9000, 33334, 33000),
        (66667, 9000, 33333, 33000),
        (0, 42000, 60000, 58000),
        (60000, 42000, 40000, 58000),
    ]
    for index, (view, (x, y, width, height)) in enumerate(zip(VIEWS, positions), 3):
        child(container, "zone", h=height, id=index, name=view[0],
              w=width, x=x, y=y)
    identifier(dashboard, "Claims cost and utilization")
    windows = child(root, "windows", source_height="1000")
    for title, *_ in VIEWS:
        window = child(windows, "window", **{"class": "worksheet", "name": title})
        cards = child(window, "cards")
        edge = child(cards, "edge", name="top")
        for card_type in ("columns", "rows", "title"):
            child(child(edge, "strip", size="2147483647"), "card", type=card_type)
    dashboard_window = child(windows, "window", **{"class": "dashboard",
                                                    "name": "Claims cost and utilization"})
    viewpoints = child(dashboard_window, "viewpoints")
    for title, *_ in VIEWS:
        child(child(viewpoints, "viewpoint", name=title), "zoom", type="entire-view")
    child(dashboard_window, "active", id="3")
    child(child(root, "explain-data", enabled_for_viewer="false",
                extreme_values_enabled_for_all="false"), "explanation-types")

    ET.indent(root, space="  ")
    ET.ElementTree(root).write(OUTPUT, encoding="utf-8", xml_declaration=True)


if __name__ == "__main__":
    build()
