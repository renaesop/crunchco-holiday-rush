"""Package a Tableau 2026.1 workbook with the verified SCO lines in a local Hyper file."""

import argparse
import csv
import hashlib
import json
import tempfile
import uuid
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from tableauhyperapi import (
    Connection,
    CreateMode,
    HyperProcess,
    Inserter,
    SqlType,
    TableDefinition,
    TableName,
    Telemetry,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PACK = HERE / "Receiving.twbx"
DATA = "Data/Receiving.hyper"
TABLE = TableName("Extract", "Extract")
DS = "federated.crunchco"
OBJECT = "Extract_CrunchCo"
CAPTION = "SCO receiving on Dec 11"
FIELD = [
    "Supplier",
    "Priority",
    "Component",
    "PO",
    "Required by",
    "Carrier",
    "Shipment",
    "Expected",
    "Order ID",
    "Line ID",
    "Shipment IDs",
    "Open orders",
    "Missing",
]
METRICS = {"Missing", "Open orders"}
TABS = [
    (
        "Candy cane calls",
        "Who can supply the 14 extra candy cane packs?",
        ["Priority", "Supplier", "PO", "Carrier", "Shipment", "Required by"],
        "Missing",
        ["Priority", "Supplier"],
    ),
    (
        "Open orders",
        "Which suppliers have the most incomplete purchase orders?",
        ["Supplier"],
        "Open orders",
        ["Priority", "Supplier"],
    ),
    (
        "Shipment detail",
        "Which lines are still short on December 11?",
        ["Component", "Supplier", "PO", "Required by", "Carrier", "Shipment"],
        "Missing",
        ["Component", "Supplier", "Priority"],
    ),
]


def records(source):
    proof = json.loads((ROOT / "verification/backlog.json").read_text())
    if hashlib.sha256(source.read_bytes()).hexdigest() != proof["extractSHA256"]:
        raise ValueError("Expected the verified SCO export from Dec 11")
    with source.open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    first = {}
    result = []
    for r in sorted(rows, key=lambda x: x["line_id"]):
        key = r["po"]
        priority = "1. Past due" if r["urgency"] == "Past due" else "2. Due today"
        # The order chart can be filtered by supplier and priority only. Both are
        # constant within a PO, so one flag per PO preserves both filter totals.
        label = (r["supplier"], priority)
        new = key not in first
        if first.setdefault(key, label) != label:
            raise ValueError("Inconsistent header on " + key)
        ship = r["shipments"]
        brief = (
            ", ".join(s[:8] for s in ship.split(", "))
            if ship != "No open shipment"
            else "No open shipment"
        )
        result.append(
            [
                r["supplier"],
                priority,
                r["product"],
                key[:8],
                r["due"],
                r["carrier"],
                brief,
                r["eta"],
                key,
                r["line_id"],
                ship,
                int(new),
                int(r["missing"]),
            ]
        )
    if (
        len(first) != len({x[:8] for x in first})
        or len(first) != 32
        or len(result) != 63
    ):
        raise ValueError("Unexpected case or ambiguous PO identifiers")
    return result


def column(parent, k):
    metric = k in METRICS
    return ET.SubElement(
        parent,
        "column",
        name=f"[{k}]",
        datatype="integer" if metric else "string",
        role="measure" if metric else "dimension",
        type="quantitative" if metric else "nominal",
    )


def instance(k):
    return f"[sum:{k}:qk]" if k in METRICS else f"[none:{k}:nk]"


def ref(k):
    return f"[{DS}].{instance(k)}"


def workbook():
    tag = ET.SubElement
    doc = ET.Element(
        "workbook",
        {
            "original-version": "26.1",
            "version": "26.1",
            "source-platform": "mac",
            "source-build": "0.0.0 (0000.0.0.0)",
            "xmlns:user": "http://www.tableausoftware.com/xml/user",
        },
    )
    tag(tag(doc, "document-format-change-manifest"), "ManifestByVersion")
    ds = tag(
        tag(doc, "datasources"),
        "datasource",
        name=DS,
        caption=CAPTION,
        inline="true",
        version="26.1",
    )
    con = tag(ds, "connection", {"class": "federated"})
    named = tag(
        tag(con, "named-connections"),
        "named-connection",
        name="hyper.receiving",
        caption="Receiving",
    )
    tag(
        named,
        "connection",
        {
            "class": "hyper",
            "dbname": DATA,
            "authentication": "auth-none",
            "author-locale": "en_US",
            "default-settings": "yes",
            "server": "",
            "sslmode": "",
            "username": "tableau_internal_user",
            "schema": "Extract",
        },
    )
    relation = {
        "connection": "hyper.receiving",
        "name": "Extract",
        "table": "[Extract].[Extract]",
        "type": "table",
    }
    tag(con, "relation", relation)
    md = tag(con, "metadata-records")
    for i, k in enumerate(FIELD):
        row = tag(md, "metadata-record", {"class": "column"})
        numeric = k in METRICS
        for key, value in [
            ("remote-name", k),
            ("remote-type", 3 if numeric else 129),
            ("local-name", f"[{k}]"),
            ("parent-name", "[Extract]"),
            ("remote-alias", k),
            ("ordinal", i),
            ("local-type", "integer" if numeric else "string"),
            ("aggregation", "Sum" if numeric else "Count"),
            ("contains-null", "false"),
        ]:
            tag(row, key).text = str(value)
        if not numeric:
            tag(row, "collation", flag="0", name="LROOT")
        tag(row, "object-id").text = f"[{OBJECT}]"
    tag(ds, "aliases", enabled="yes")
    for k in FIELD:
        column(ds, k)
    tag(
        ds,
        "column",
        name=f"[__tableau_internal_object_id__].[{OBJECT}]",
        caption="Receiving",
        datatype="table",
        role="measure",
        type="quantitative",
    )
    obj = tag(
        tag(tag(ds, "object-graph"), "objects"),
        "object",
        id=OBJECT,
        caption="Receiving",
    )
    tag(tag(obj, "properties", context=""), "relation", relation)
    sheets = tag(doc, "worksheets")
    wins = tag(doc, "windows", {"source-height": "30"})
    for i, (sheet, title, dims, measure, filters) in enumerate(TABS):
        ws = tag(sheets, "worksheet", name=sheet)
        text = tag(tag(tag(ws, "layout-options"), "title"), "formatted-text")
        tag(text, "run", bold="true", fontsize="15", fontcolor="#15473C").text = title
        table = tag(ws, "table")
        view = tag(table, "view")
        tag(tag(view, "datasources"), "datasource", name=DS, caption=CAPTION)
        deps = tag(view, "datasource-dependencies", datasource=DS)
        fields = sorted(
            set(
                dims
                + [measure, "Priority"]
                + filters
                + (["Component"] if i == 0 else [])
            )
        )
        for k in fields:
            column(deps, k)
        for k in fields:
            tag(
                deps,
                "column-instance",
                column=f"[{k}]",
                derivation="Sum" if k == measure else "None",
                name=instance(k),
                pivot="key",
                type="quantitative" if k == measure else "nominal",
            )
        if i == 0:
            only = tag(
                view, "filter", {"class": "categorical", "column": ref("Component")}
            )
            tag(
                only,
                "groupfilter",
                {
                    "function": "member",
                    "level": instance("Component"),
                    "member": '"PART001 · Candy Canes (12 ct)"',
                },
            )
        for field in filters:
            tag(view, "filter", {"class": "categorical", "column": ref(field)})
        tag(view, "aggregation", value="true")
        tag(table, "style")
        panel = tag(
            tag(table, "panes"),
            "pane",
            {"selection-relaxation-option": "selection-relaxation-allow"},
        )
        tag(tag(panel, "view"), "breakdown", value="auto")
        tag(panel, "mark", {"class": "Bar"})
        enc = tag(panel, "encodings")
        if i != 1:
            tag(enc, "color", column=ref("Priority"))
        tag(enc, "text", column=ref(measure))
        rule = tag(tag(panel, "style"), "style-rule", element="mark")
        tag(rule, "format", attr="mark-labels-show", value="true")
        tag(table, "rows").text = (
            "(" + " / ".join(map(ref, dims)) + ")" if len(dims) > 1 else ref(dims[0])
        )
        tag(table, "cols").text = ref(measure)
        token = uuid.uuid5(
            uuid.NAMESPACE_URL,
            "https://github.com/renaesop/crunchco-holiday-rush/" + sheet,
        )
        tag(ws, "simple-id", uuid="{" + str(token).upper() + "}")
        win = tag(
            wins, "window", {"class": "worksheet", "name": sheet, "maximized": "true"}
        )
        cards = tag(win, "cards")
        strip = tag(tag(cards, "edge", name="right"), "strip", size="210")
        for k in filters:
            tag(strip, "card", type="filter", param=ref(k), mode="check")
        if i != 1:
            tag(strip, "card", type="color", param=ref("Priority"))
        tag(tag(win, "viewpoint"), "zoom", type="fit-width")
    ET.indent(doc)
    return ET.tostring(doc, encoding="utf-8", xml_declaration=True)


def build(source, output):
    data = records(source)
    with tempfile.TemporaryDirectory() as d:
        target = Path(d) / "Receiving.hyper"
        schema = TableDefinition(
            TABLE,
            [
                TableDefinition.Column(
                    k, SqlType.int() if k in METRICS else SqlType.text()
                )
                for k in FIELD
            ],
        )
        with (
            HyperProcess(
                Telemetry.DO_NOT_SEND_USAGE_DATA_TO_TABLEAU, parameters={"log_dir": d}
            ) as engine,
            Connection(engine.endpoint, str(target), CreateMode.CREATE) as conn,
        ):
            conn.catalog.create_schema("Extract")
            conn.catalog.create_table(schema)
            with Inserter(conn, schema) as writer:
                writer.add_rows(data)
                writer.execute()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
            z.writestr("Receiving.twb", workbook())
            z.write(target, DATA)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("source", type=Path)
    ap.add_argument("--output", type=Path, default=PACK)
    args = ap.parse_args()
    build(args.source, args.output)
