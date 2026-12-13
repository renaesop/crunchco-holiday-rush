"""Compare a rendered browser demo with the contest planner on every allowed input.

Install Playwright and Chromium separately. The app itself has no dependencies.
"""
import argparse
import csv
import json
import sys
from datetime import date
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reserve


def check_arrival(page, orders, base, proposal, capacity):
    """Check every slider position against the CSV orders, including each component."""
    extra = [o for o in orders if o in proposal and o not in base]
    if not extra:
        assert page.locator("#arrival").is_hidden()
        return 0
    slider = page.locator("#packs")
    assert slider.is_visible()
    assert slider.input_value() == str(len(proposal) - len(base))
    assert int(slider.get_attribute("max")) == len(extra)
    assert all(o.needs["PART001"] == 1 for o in extra)
    page.locator("#added-list summary").click()
    slider.press("Home")
    for n in range(len(extra) + 1):
        if n:
            slider.press("ArrowRight")
        assert slider.input_value() == str(n)
        selected = base + extra[:n]
        for part, stock in capacity.items():
            used = sum(o.needs.get(part, 0) for o in selected)
            if part == "PART001":
                assert used == stock + n
            else:
                assert used <= stock
        total, baskets, cents = reserve.totals(selected)
        assert page.locator("#projected").inner_text() == (
            f"{total} orders · {baskets} baskets · ${cents/100:,.2f}")
        assert f"Keep all {len(base)} original bookings." in page.locator("#change").inner_text()
        assert page.locator("#included").inner_text() == (
            " · ".join(o.uid[:8] for o in extra[:n]) or "No additions at this quantity.")
    # Leave the maximum forecast selected while verifying both live-stock CSVs.
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    return len(extra) + 1


def check(page, data, url, mobile):
    failures = []
    page.on("pageerror", lambda err: failures.append(str(err)))
    page.goto(url, timeout=45000, wait_until="domcontentloaded")
    if (url.startswith("https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/") and
            page.title() == "External Content Notice | rawgit.hack"):
        page.get_by_text("Open the page", exact=True).click()
    page.set_default_timeout(18000)
    page.locator("#results strong").first.wait_for()
    if mobile:
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
    assert page.locator("#tablebody tr").count() == 21
    page.locator(".filter.Add").click()
    assert page.locator("#tablebody tr").count() == 14
    page.locator(".filter.Defer").click()
    page.locator("#search").fill("D45BC476")
    assert page.locator("#tablebody tr").count() == 1
    page.locator(".trace").first.click()
    assert page.locator("#base .lot").count() and "Short by 2" in page.locator("#proposal").inner_text()
    page.locator("#close").click()
    page.locator(".next summary").click()
    assert "2f68421d" in page.locator("#trace").inner_text()
    assert "d9882c88" in page.locator("#trace").inner_text()
    page.locator(".next summary").click()
    page.locator("#reset").click()
    assert page.locator("#search").input_value() == ""
    orders = [o for o in reserve.orders(data, "Open") if o.due <= reserve.CUTOFF]
    lots = reserve.csv_lots(data)
    days = [14, 15, 16]
    holds = [""] + [lot[1] for lot in lots["PART001"]]
    weights = json.loads(reserve.POLICY.read_text())
    plans = draws = downloads = forecasts = 0
    for day in days:
        page.select_option("#day", str(day))
        for hold in holds:
            page.select_option("#lot", hold)
            bins = dict(lots, PART001=[x for x in lots["PART001"] if x[1] != hold])
            base, proposal, _ = reserve.compare(orders, bins, weights, date(2026, 12, day))
            capacity = reserve.capacity(bins)
            union = [o for o in orders if o in base or o in proposal]
            gaps = {part: max(0, sum(o.needs.get(part, 0) for o in union) - n)
                    for part, n in capacity.items()}
            assert all(v == 0 or k == 'PART001' for k, v in gaps.items())
            forecasts += check_arrival(page, orders, base, proposal, capacity)
            state = page.evaluate("""() => ({
                gap: state.gap, base: state.basePicks, proposal: state.proposalPicks,
                labels: orders.map(o=>[o.id,state.label(o)])
            })""")
            assert state["gap"] == gaps["PART001"]
            labels = {(True,True): "Keep", (False,True): "Add", (True,False): "Defer", (False,False): "Wait"}
            assert state["labels"] == [[o.uid, labels[o in base, o in proposal]] for o in orders]
            for src, plan, button in [("base", base, "#before"), ("proposal", proposal, "#after")]:
                expected = list(reserve.picks(plan, bins))
                assert [tuple(map(str, row)) for row in state[src]] == expected, (day, hold, src)
                plans += 1
                draws += len(expected)
                if (day, hold) in [(14, ""), (15, holds[1])]:
                    with page.expect_download() as info:
                        page.locator(button).click()
                    with info.value.path().open(newline="") as f:
                        reader = csv.reader(f)
                        assert next(reader) == ["order", "part", "lot", "quantity", "expires"]
                        assert list(map(tuple, reader)) == expected
                    downloads += 1
    page.locator("#reset").click()
    assert page.locator("#results strong").all_text_contents() == ["89", "182", "$9,058.18"]
    assert page.locator("#packs").input_value() == "7"
    assert page.locator("#projected").inner_text() == "89 orders · 179 baskets · $8,923.21"
    assert not page.locator("#added-list").evaluate("el => el.open")
    assert not failures, failures
    return dict(scenarios=plans//2, forecasts=forecasts, plans=plans, allocations=draws,
                downloads=downloads, errors=failures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--url", default=(ROOT / "demo/index.html").as_uri())
    args = parser.parse_args()
    with sync_playwright() as api:
        browser = api.chromium.launch()
        for w, h in [(1366, 900), (390, 844)]:
            page = browser.new_page(viewport={"width":w, "height":h}, has_touch=w<500)
            print(w, check(page, args.dataset, args.url, w < 500), flush=True)
            page.close()
        browser.close()
