"""Check the workbook package, Tableau fields and actual filter results in Hyper."""

import argparse
import hashlib
import json
import tempfile
import zipfile
from pathlib import Path

from build import DATA, DS, FIELD, METRICS, PACK, TABS, instance, records, ref
from lxml import etree as ET
from tableaudocumentapi import Workbook
from tableauhyperapi import Connection, HyperProcess, Telemetry


def validate(doc, path):
    xsd = ET.parse(str(path))
    # The published file declares two namespace imports with no schemaLocation.
    # No attributes from those namespaces are present here. Only supply the
    # unused external declarations, leaving Tableau's own definitions intact.
    assert not any(key.startswith("{") for node in doc.iter() for key in node.attrib)
    with tempfile.TemporaryDirectory() as d:
        for ns in xsd.findall("{http://www.w3.org/2001/XMLSchema}import"):
            url = ns.attrib["namespace"]
            declarations = {
                "http://www.w3.org/XML/1998/namespace": '<xs:attribute name="base" type="xs:anyURI"/>',
                "http://www.tableausoftware.com/xml/user": '<xs:attributeGroup name="UserAttributes-AG"/>',
            }
            dest = Path(d) / (str(list(declarations).index(url)) + ".xsd")
            dest.write_text(
                f'<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" targetNamespace="{url}">{declarations[url]}</xs:schema>'
            )
            ns.set("schemaLocation", dest.as_uri())
        ET.XMLSchema(xsd).assertValid(doc)


def check(pack, source, xsd):
    with zipfile.ZipFile(pack) as z:
        assert sorted(z.namelist()) == [DATA, "Receiving.twb"]
        twb = ET.fromstring(z.read("Receiving.twb"))
        payload = z.read(DATA)
    if xsd:
        validate(twb, xsd)
    wb = Workbook(str(pack))
    assert wb.worksheets == [item[0] for item in TABS]
    assert wb.datasources[0].connections[0].dbname == DATA
    assert len(wb.datasources) == 1 and len(wb.datasources[0].connections) == 1
    assert twb.find(".//named-connection/connection").get("class") == "hyper"
    assert twb.find(".//relation").get("table") == "[Extract].[Extract]"
    assert [r.text for r in twb.findall(".//metadata-record/remote-name")] == FIELD
    for ws, win, config in zip(
        twb.findall("./worksheets/worksheet"), twb.findall("./windows/window"), TABS
    ):
        name, title, dimensions, measure, filters = config
        assert ws.findtext("layout-options/title/formatted-text/run") == title
        assert ws.get("name") == win.get("name") == name
        bound = {f"[{DS}]." + c.get("name") for c in ws.findall(".//column-instance")}
        assert {ref(k) for k in dimensions + [measure] + filters} <= bound
        assert ws.findtext("table/cols") == ref(measure) and measure in METRICS
        assert all(ref(k) in ws.findtext("table/rows") for k in dimensions)
        assert [n.get("param") for n in win.findall('.//card[@type="filter"]')] == [
            ref(k) for k in filters
        ]
        assert {f.get("column") for f in ws.findall(".//filter")} <= bound
    only = twb.find("./worksheets/worksheet/table/view/filter/groupfilter")
    assert only.get("level") == instance("Component")
    component = json.loads(only.get("member"))
    assert component == "PART001 · Candy Canes (12 ct)"
    with tempfile.TemporaryDirectory() as d:
        db = Path(d) / "Receiving.hyper"
        db.write_bytes(payload)
        with (
            HyperProcess(
                Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_dir": d}
            ) as h,
            Connection(h.endpoint, str(db)) as c,
        ):
            select = c.execute_list_query
            rows = select('SELECT * FROM "Extract"."Extract" ORDER BY "Line ID"')
            assert len(rows) == 63 and len({r[8] for r in rows}) == 32
            if source:
                assert rows == records(source)
            targets = select("""SELECT "Priority","Supplier","PO","Shipment",SUM("Missing")
                FROM "Extract"."Extract" WHERE "Component"='PART001 · Candy Canes (12 ct)'
                GROUP BY 1,2,3,4 ORDER BY 1""")
            assert targets == [
                [
                    "1. Past due",
                    "Cocoa Ridge Chocolatiers",
                    "2f68421d",
                    "d9882c88",
                    440,
                ],
                [
                    "2. Due today",
                    "Harvest Hollow Nut Co.",
                    "01ac1c54",
                    "cbe56f78",
                    210,
                ],
            ]
            # Test all combinations available on the order chart. No SKU filter there.
            groups = select("""SELECT "Supplier","Priority",SUM("Open orders"),COUNT(DISTINCT "Order ID")
                FROM "Extract"."Extract" GROUP BY 1,2""")
            assert all(g[2] == g[3] for g in groups) and sum(g[2] for g in groups) == 32
            assert select("""SELECT SUM("Missing") FROM "Extract"."Extract"
                WHERE "Supplier"='Cocoa Ridge Chocolatiers' AND "Priority"='1. Past due'
                AND "Component"='PART001 · Candy Canes (12 ct)' """) == [[440]]
    return {
        "sha256": hashlib.sha256(pack.read_bytes()).hexdigest(),
        "schemaVerified": xsd is not None,
        "sourceCompared": source is not None,
        "worksheets": wb.worksheets,
        "shortLines": len(rows),
        "distinctOrders": 32,
        "supplierPriorityGroups": len(groups),
        "candyCaneOrders": targets,
        "desktopRenderVerified": False,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workbook", type=Path, default=PACK)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--xsd", type=Path)
    args = parser.parse_args()
    print(json.dumps(check(args.workbook, args.source, args.xsd), indent=2))
