# Receiving review in Tableau

Open [Receiving.twbx](Receiving.twbx) in Tableau Desktop 2026.1 or newer. Follow the [two-shipment decision](../../README.md#decide-in-tableau). The [browser planner](../../README.md#try-a-stock-decision-in-the-browser) works independently of Tableau.

The workbook contains a Hyper database with one row per short purchase line, using the SC namespace export from Dec 11. The package embeds neither the warehouse server address nor any credentials. The Tableau connection points to `Data/Receiving.hyper` inside the package. PO and shipment labels are shortened for readability. Full IDs remain in the underlying table. The build checks the export digest and refuses ambiguous PO labels.

## Verify the downloaded file

Use Python 3.12 in an isolated directory. The following commands start in the repository root. Desktop rendering requires Tableau separately.

```sh
python3.12 -m venv /tmp/rush-tableau
export T=/tmp/rush-tableau/bin/python
"$T" -m pip install -r bi/tableau/requirements.txt
"$T" bi/tableau/check.py
```

The check uses Tableau's Document API to read the workbook and Hyper API to query the packaged database. It checks all 11 supplier and priority combinations against distinct order IDs. The 63 lines cover 32 orders. The filter on the first sheet restricts the bars to candy canes. The late line has 440 packs, and the line due today has 210. See [verification](../../verification/tableau.json).

## Rebuild from SCO and compare

Use the [pinned contest case](../../README.md#verify-without-a-model) and an [installed SCO instance](../../README.md#run-on-a-local-contest-instance) with `IRIS_CONTAINER` and `RUSH_DATASET` set. The existing export script checks supplier counts against native IRIS BI pivots before writing the CSV. The archived digest is for this particular dataset, including record order.

```sh
python3 bi/refresh.py
python3 tests/check_backlog.py "$RUSH_DATASET" bi/rill/backlog.csv
"$T" bi/tableau/build.py bi/rill/backlog.csv --output /tmp/Receiving.twbx
curl -fsSL https://raw.githubusercontent.com/tableau/tableau-document-schemas/40ed4ca1a86996d6e57af1cdb95145e8696bab3c/schemas/2026_1/twb_2026.1.0.xsd -o /tmp/rush-tableau/twb.xsd
"$T" bi/tableau/check.py --workbook /tmp/Receiving.twbx --source bi/rill/backlog.csv --xsd /tmp/rush-tableau/twb.xsd
```

The optional schema check uses [Tableau's 2026.1 XSD](https://github.com/tableau/tableau-document-schemas). It supplies declarations for two unused external namespace imports with no file locations. The check explicitly rejects any attributes from those namespaces. The source check compares every extracted row. Hyper may assign different file-level metadata on successive builds, so a rebuild can have a different binary digest. Desktop rendering has not been tested.
