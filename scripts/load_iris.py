"""Run inside an IRIS session in SC with %SYS.Python. Never removes existing data."""
import csv
import os
import tempfile
from pathlib import Path
import iris

TABLES = ("Location", "Supplier", "Product", "Carrier", "ProductInventory",
          "PurchaseOrder", "PurchaseOrderLine", "SupplyShipment", "SupplyShipmentLine")
base = Path(os.environ.get("RUSH_STAGE", "/tmp/rush-input"))
for table in TABLES:
    path = base / f"{table}.csv"
    target = f'SC_Data."{table}"'
    present = {str(item[0]) for item in iris.sql.exec(f'SELECT "uid" FROM {target}')}
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        fields = reader.fieldnames
        rows = list(reader)
    required = {row["uid"] for row in rows}
    if len(required) != len(rows):
        raise ValueError(f"Duplicate source keys for {table}")
    additions = [row for row in rows if row["uid"] not in present]
    if additions:
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", newline="", delete=False) as temp:
            writer = csv.DictWriter(temp, fieldnames=fields)
            writer.writeheader()
            writer.writerows(additions)
        try:
            columns = ",".join(f'"{name}"' for name in fields)
            stmt = (f"LOAD DATA FROM FILE '{temp.name}' INTO {target}({columns}) "
                    f'VALUES ({columns}) USING {{"from":{{"file":{{"header":"1"}}}}}}')
            iris.sql.exec(stmt)
        finally:
            os.unlink(temp.name)
    stored = {str(item[0]) for item in iris.sql.exec(f'SELECT "uid" FROM {target}')}
    missing = required - stored
    if missing:
        raise RuntimeError(f"{table}: {len(missing)} source rows missing, e.g. {min(missing)}")
    print(f"{table}: {len(required)} source keys verified")
