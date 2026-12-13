"""Compare cookie inspection reports with daily allocations from the case CSVs."""
import argparse
import csv
import json
import time
from collections import defaultdict
from datetime import date
from pathlib import Path

from playwright.sync_api import sync_playwright

from check_demo import ROOT, reserve, scheduled_rows


def allocations(plan, bins):
    result = defaultdict(list)
    for order, part, lot, units, *_ in scheduled_rows(plan, bins):
        result[order, part].append((lot, int(units)))
    return result


def describe(entries):
    return " | ".join(f"{lot} x {n}" for lot, n in entries if lot != "SHORT")


def expected(plan, bins, cookies, cutoff, held):
    before = allocations(plan, bins)
    priority = defaultdict(list)
    for order in plan:
        if order.due <= cutoff:
            for part in cookies:
                for lot, qty in before[order.uid, part]:
                    priority[part, lot].append((order.uid, qty))
    reports = []
    for (part, lot), picks in priority.items():
        # A test-only last resort keeps the single-day reference allocator running
        # after exhaustion. Every draw on this sentinel is a deficit.
        available = [x for x in bins[part] if x[1] != lot]
        available.append(("2099-01-01 00:00:00", "SHORT", 100000))
        after = allocations(plan, {**bins, part: available})
        expire = next(e for e, uid, _ in bins[part] if uid == lot)
        lines, missing, first = [], 0, None
        for order in sorted(plan):
            qty = order.needs.get(part, 0)
            if not qty:
                continue
            key = order.uid, part
            deficit = sum(n for uid, n in after[key] if uid == "SHORT")
            day = max(order.due, reserve.SNAPSHOT)
            if deficit and first is None:
                first = (day.day, order.uid[:8])
            missing += deficit
            lines.append([cutoff.isoformat(), held, lot, part, order.uid, day.isoformat(),
                          str(qty), describe(before[key]), describe(after[key]),
                          str(qty-deficit), str(deficit)])
        reports.append(((-missing, first[0] if first else 99, expire, lot), picks, first, lines))
    return sorted(reports)


def check(page, data, url, desktop):
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.goto(url, timeout=45000, wait_until="domcontentloaded")
    if (url.startswith("https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/") and
            page.title() == "External Content Notice | rawgit.hack"):
        page.get_by_text("Open the page", exact=True).click()
    page.set_default_timeout(15000)
    page.locator("#results strong").first.wait_for()
    lots = reserve.csv_lots(data)
    cookies = {r["ID"] for r in reserve.rows(data, "products")
               if r["Category"] == "Cookies" and r["Type"] == "Part"}
    orders = [o for o in reserve.orders(data, "Open") if o.due <= reserve.CUTOFF]
    weights = json.loads(reserve.POLICY.read_text())
    holds = [""] + [x[1] for x in lots["PART001"]]
    scenarios = downloads = rows = 0
    default = {}
    for day in (14, 15, 16):
        cutoff = date(2026, 12, day)
        page.select_option("#day", str(day))
        for held in holds if desktop else (holds[0], holds[-1]):
            page.select_option("#lot", held)
            bins = dict(lots, PART001=[x for x in lots["PART001"] if x[1] != held])
            _, plan, _ = reserve.compare(orders, bins, weights, cutoff)
            reports = expected(plan, bins, cookies, cutoff, held)
            page.locator("#weather-open").click()
            count = len(reports)
            ids = {uid for _, picks, *_ in reports for uid, _ in picks}
            units = sum(n for _, picks, *_ in reports for _, n in picks)
            summary = f"Through Dec {day} · {len(ids)} orders · {units} packs · {count} lots"
            assert page.inner_text("#cookie-summary") == summary
            assert f"all {len(plan)} OpenEvolve orders" in page.inner_text("#cookie-scope")
            assert page.locator("#warehouse").evaluate("d => d.scrollWidth <= d.clientWidth")
            tickets = page.locator("#cookie-list .ticket")
            assert tickets.count() == count
            for i, ((negative, _, _, uid), picks, first, lines) in enumerate(reports):
                ticket = tickets.nth(i)
                text = ticket.inner_text()
                packs = sum(n for _, n in picks)
                assert uid[:8] in text and f"{packs} packs for {len(picks)} order" in text
                if first:
                    unit = "pack" if negative == -1 else "packs"
                    assert f"{-negative} {unit} short · first gap Dec {first[0]} · {first[1]}" in text
                else:
                    assert "Other lots cover every order." in text
                if day == 14 and not held:
                    default[uid[:8]] = dict(packs=packs, orders=len(picks), short=-negative, first=first)
                # Space the exports out as in check_demo so Chromium accepts each download.
                time.sleep(0.18)
                with page.expect_download() as event:
                    ticket.locator("button").click()
                file = event.value
                assert file.suggested_filename == f"review-inspect-{uid[:8]}-dec{day}-{held[:8] or 'all'}.csv"
                with file.path().open(encoding="utf-8", newline="") as f:
                    reader = csv.reader(f)
                    assert next(reader) == ["priority_through", "existing_hold", "test_hold", "part",
                                            "order", "ship_date", "required", "scheduled_lots",
                                            "remaining_lots", "allocated", "uncovered"]
                    actual = list(reader)
                    assert actual == lines, (cutoff, held, uid, actual[:1], lines[:1])
                rows += len(lines)
                downloads += 1
            page.locator("#dismiss").click()
            assert page.input_value("#lot") == held
            scenarios += 1
    assert not errors, errors
    return dict(scenarios=scenarios, downloads=downloads, orderRows=rows, default=default, errors=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--url", default=(ROOT / "demo/index.html").as_uri())
    args = parser.parse_args()
    with sync_playwright() as api:
        browser = api.chromium.launch()
        for width in (1366, 390, 320):
            page = browser.new_page(viewport={"width": width, "height": 840}, has_touch=width < 500)
            print(width, json.dumps(check(page, args.dataset, args.url, width == 1366)), flush=True)
            page.close()
        browser.close()
