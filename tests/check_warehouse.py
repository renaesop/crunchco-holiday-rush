"""Compare the shipping desk to the native KPI, the backlog export and every warehouse lot."""
import argparse
import csv
import json
import sys
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reference


def check_calls(page, data, pending):
    """Reconcile downloads to original carrier records, independently of the demo export."""
    as_of = date(2026, 12, 11)
    carriers = {c["ID"]: c["Name"] for c in reference.load(data, "carriers")}
    shipments = {s["ID"]: s for s in reference.load(data, "supplyShipments") if s["Status"] == "Shipped"}
    legs = {}
    for line in reference.load(data, "supplyShipmentLines"):
        if line["ShipmentId"] in shipments:
            assert line["OrderLineId"] not in legs
            legs[line["OrderLineId"]] = line["ShipmentId"]
    groups = {}
    for row in pending:
        groups.setdefault(row["po"], []).append(row)

    assert page.locator("#route-count").inner_text() == "28 orders need a call · 4 contacts"
    buttons = page.locator("#call-routes button")
    assert buttons.count() == 5
    totals, seen = {}, set()
    for button in buttons.all():
        with page.expect_download() as req:
            button.click()
        download = req.value
        with download.path().open(encoding="utf-8", newline="") as f:
            sheet = list(csv.DictReader(f))
        assert sheet
        owner = sheet[0]["contact"]
        assert owner in button.inner_text() and owner not in totals
        assert sheet == sorted(sheet, key=lambda r: (r["eta"], r["due"], r["po"]))
        totals[owner] = [len(sheet), sum(int(r["packs_short"]) for r in sheet)]
        for row in sheet:
            po = row["po"]
            assert po not in seen
            seen.add(po)
            parts = groups[po]
            assert row["as_of"] == as_of.isoformat()
            assert row["supplier"] == parts[0]["supplier"] and row["due"] == parts[0]["due"]
            assert int(row["packs_short"]) == sum(int(p["missing"]) for p in parts)
            assert row["items"].split(" / ") == [f"{p['product']} × {p['missing']}" for p in parts]
            assert {legs.get(p["line_id"], "") for p in parts} == {row["shipment"]}
            if row["shipment"]:
                route = shipments[row["shipment"]]
                assert row["carrier"] == carriers[route["CarrierID"]]
                eta = date.fromisoformat(route["ETA"][:10])
                assert row["eta"] == eta.isoformat()
                if eta >= as_of:
                    key, who, task = "monitor", "Receiving desk", "Check for receipt on the ETA date"
                else:
                    key, who = route["CarrierID"], row["carrier"]
                    task = "Request proof of delivery or a revised ETA"
            else:
                assert row["carrier"] == row["eta"] == ""
                key, who, task = "supplier", row["supplier"], "Request a dispatch reference"
            assert row["contact"] == owner == who and row["action"] == task
            assert download.suggested_filename == f"receiving-{key}-{as_of}.csv"
    assert seen == groups.keys()
    assert totals == {"FedEx": [12, 6700], "DHL": [8, 4880], "UPS": [7, 3390],
                      "Harvest Hollow Nut Co.": [1, 680], "Receiving desk": [4, 1570]}
    return totals


def check_cutoffs(page, inventory, products, held=""):
    """Rebuild each exported list independently using calendar dates from the contest file."""
    q = page.locator
    start = date(2026, 12, 11)
    monday = date(2026, 12, 14)
    warehouse = [r for r in inventory if r["LocationId"] == "LOC-WARE-001" and r["id"] != held]
    names = {p["ID"]: p["Name"] for p in products}
    base = reference.shelf_life(warehouse, start)["bands"]["Ship 22+ days"][1]
    assert q("#ship-date option").count() == 15
    exported = 0
    for n in range(10, 25):
        when = date(2026, 12, n)
        q("#ship-date").select_option(when.isoformat())
        total = reference.shelf_life(warehouse, when)["bands"]["Ship 22+ days"][1]
        assert q("#stock-count").inner_text() == f"{total:,} packs clear on Dec {n}"
        rows = []
        for row in warehouse:
            expiry = date.fromisoformat(row["ExpirationDate"][:10])
            last = expiry - timedelta(days=22)
            if start <= last < when and Decimal(row["Quantity"]) > 0:
                rows.append([start.isoformat(), when.isoformat(), row["ProductId"], names[row["ProductId"]],
                             row["id"], str(int(Decimal(row["Quantity"]))), expiry.isoformat(), last.isoformat()])
        rows.sort(key=lambda r: (r[-1], r[4]))
        assert sum(int(r[5]) for r in rows) == max(base-total, 0)
        assert q("#cutoff-details").is_visible() == bool(rows)
        assert q("#cutoff-queue button").count() == len(rows)
        if held:
            assert held[:8] in q("#stock-change").inner_text()
        if not rows:
            continue
        if not q("#cutoff-details").evaluate("el => el.open"):
            q("#cutoff-label").click()
        assert q("#warehouse").evaluate("el => el.scrollWidth <= el.clientWidth")
        if held and when not in (monday, date(2026, 12, 24)):
            continue
        # Chromium can drop the eleventh rapid download. Pace the two test batches.
        if n == 20:
            page.wait_for_timeout(1100)
        with page.expect_download() as req:
            q("#cutoff-download").click()
        download = req.value
        assert download.suggested_filename == f"shelf-life-{when.isoformat()}-{held[:8] or 'all'}.csv"
        with download.path().open(encoding="utf-8", newline="") as f:
            header, *actual = csv.reader(f)
        assert header == "snapshot ship_date item product lot packs expiry last_ship_date".split()
        assert rows == actual
        exported += len(rows)

    q("#ship-date").select_option(start.isoformat())
    assert "3,457 packs" in q("#stock-change").inner_text()
    q("#stock-jump").click()
    assert q("#ship-date").input_value() == monday.isoformat()
    assert q("#cutoff-details").evaluate("el => el.open")
    for i, (part, lot, units) in enumerate([("PART002", "1c9129bd", "1,560"),
                                             ("PART010", "6742eed0", "1,804"),
                                             ("PART004", "7c6c1fec", "93")]):
        if i:
            q("#cutoff-label").click()
        btn = q("#cutoff-queue button").nth(i)
        assert part in btn.inner_text() and lot in btn.inner_text() and units+" packs" in btn.inner_text()
        btn.click()
        assert q("#product-id").input_value() == part
        assert lot in q("#lot-reasons .deadline").inner_text()
        assert "Shelf life too short" in q("#lot-reasons .deadline").inner_text()
        assert "First eligible" in q("#lot-result").inner_text() and lot not in q("#lot-result").inner_text()
    q("#stock-jump").click()
    assert q("#ship-date").input_value() == start.isoformat()
    return exported


def check(page, data, url):
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.set_default_timeout(12000)
    page.goto(url, wait_until="domcontentloaded", timeout=45000)
    if (url.startswith("https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/") and
            page.title() == "External Content Notice | rawgit.hack"):
        page.get_by_text("Open the page", exact=True).click()
    q = page.locator
    q("#otif").wait_for()
    assert page.evaluate("document.body.scrollWidth <= innerWidth")

    def fits():
        assert q("#warehouse").evaluate("el => el.scrollWidth <= el.clientWidth")

    assert q("#otif").inner_text() == "79.4% on time in full"
    assert q("#eligible").inner_text() == "16 of 24 items pickable"
    q("#suppliers-open").click()
    brief = reference.warehouse_brief(data, date(2026, 12, 11))
    suppliers = sorted(brief["suppliers"].values(), key=lambda v: v["percent"])
    with (ROOT / "demo/shortages.csv").open(newline="", encoding="utf-8") as f:
        pending = list(csv.DictReader(f))
    seen = set()
    for i, v in enumerate(suppliers):
        q("#vendor").select_option(index=i)
        label = q("#vendor option:checked").inner_text()
        assert label == f"{v['name']} · {v['percent']:.1f}%"
        assert q("#performance").inner_text().strip() == (
            f"{v['onTimeInFull']} of {v['due']} on time in full · "
            f"{v['lateCompleted']} late arrivals · {v['openShort']} still short")
        rows = q("#call-list .ticket")
        assert rows.count() == v["openShort"]
        for box in rows.all():
            po = box.locator("code").inner_text().removeprefix("PO ")
            assert po not in seen
            seen.add(po)
            expected = [item for item in pending if item["supplier"] == v["name"] and item["po"] == po]
            assert box.locator("b").inner_text() == "Due " + expected[0]["due"]
            assert Counter(box.locator("div").all_text_contents()) == Counter(
                f"{r['product']} · {r['missing']} missing" for r in expected)
        fits()
    assert seen == {r["po"] for r in pending}
    call_sheets = check_calls(page, data, pending)
    # Start the next set of downloads outside Chromium's rapid-download window.
    page.wait_for_timeout(1100)
    page.keyboard.press("Escape")
    assert q("#suppliers-open").evaluate("el => document.activeElement === el")
    q("#bins-open").click()
    inventory = reference.load(data, "productInventory")
    products = reference.load(data, "products")
    assert q("#product-id option").count() == len(products) == 24
    exported = check_cutoffs(page, inventory, products)
    count = 0
    classifications = 0
    for day in (date(2026, 12, n) for n in range(10, 25)):
        q("#ship-date").select_option(day.isoformat())
        result = reference.warehouse_brief(data, day)
        for product in products:
            part = product["ID"]
            q("#product-id").select_option(part)
            answer = result["firstUsableLot"].get(part)
            status = q("#lot-result").inner_text()
            assert result["excludeThrough"] in status
            if answer:
                assert answer["id"] in status and answer["expires"][:10] in status
                assert f'{int(Decimal(answer["quantity"]))} units available' in status
            else:
                assert "No lots recorded" in status or "No eligible lot" in status
            bins = sorted([r for r in inventory if r["ProductId"] == part and r["LocationId"] == "LOC-WARE-001"],
                          key=lambda r: (r["ExpirationDate"], r["id"]))
            shown = q("#lot-reasons .ticket").all_inner_texts()
            assert len(shown) == len(bins)
            for row, text in zip(bins, shown):
                remaining = (date.fromisoformat(row["ExpirationDate"][:10]) - day).days
                expected = ("Out of stock" if Decimal(row["Quantity"]) <= 0 else
                            "Expired" if remaining < 0 else
                            "Shelf life too short" if remaining <= 21 else
                            "First eligible" if row["id"] == answer["id"] else "Eligible")
                assert text.splitlines()[0] == expected and row["id"] in text
                classifications += 1
            fits()
            count += 1
    q("#dismiss").click()
    q("#lot").select_option(index=1)
    held = q("#lot").input_value()
    q("#bins-open").click()
    exported += check_cutoffs(page, inventory, products, held)
    q("#product-id").select_option("PART001")
    held_line = q("#lot-reasons .ticket").filter(has_text=held).inner_text()
    assert held_line.startswith("On hold") and held not in q("#lot-result").inner_text()
    q("#dismiss").click()
    q("#weather-open").click()
    assert "75%" in q("#observed").inner_text() and "2026-12-04" in q("#observed").inner_text()
    replay = json.loads((ROOT / "verification/alerts.json").read_text())["actions"]
    active = False
    for i, row in enumerate(replay):
        q("#steps button").nth(i).click()
        humidity = row["humidity"]
        if humidity >= 85 and not active:
            active, label = True, "Issue opened"
        elif humidity <= 75 and active:
            active, label = False, "Issue closed"
        else:
            label = "Issue stays open" if active else "No open issue"
        assert q("#issue-result b").inner_text() == f"Step {i+1} · {humidity}% · {label}"
        assert q("#cookie-check").is_visible() == active
        assert q("#steps [aria-pressed=true]").inner_text() == f"{humidity}%"
        fits()
    q("#dismiss").click()
    q("#reset").click()
    assert q("#product-id").input_value() == "PART004" and not q("#lot").input_value()
    assert q("#ship-date").input_value() == "2026-12-11"
    assert not errors, errors
    return dict(suppliers=len(suppliers), openOrders=len(seen), missingLines=len(pending),
                productDatePairs=count, lotClassifications=classifications, holdChecked=True,
                cutoffExportRows=exported, callSheetsOrdersAndPacks=call_sheets,
                issueStates=len(replay), errors=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--url", default=(ROOT / "demo/index.html").as_uri())
    args = parser.parse_args()
    with sync_playwright() as api:
        browser = api.chromium.launch()
        for width in (1366, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 840}, has_touch=width < 500)
            print(width, json.dumps(check(page, args.dataset, args.url)), flush=True)
            page.close()
        browser.close()
