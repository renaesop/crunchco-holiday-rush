"""Compare a rendered browser demo with the contest planner on every allowed input.

Install Playwright and Chromium separately. The app itself has no dependencies.
"""
import argparse
import csv
import json
import sys
import time
from datetime import date, timedelta
from itertools import combinations
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import reserve


def customer_bound(movable, waiting, incoming, gain, accounts, packs):
    # Independently bound calls by trying every subset of customers. The
    # cheapest replacements establish an upper bound on extra order count.
    # A displayed plan that attains this lower bound certifies optimality.
    owners, _ = accounts
    by_store = {}
    for o in movable:
        by_store.setdefault(owners[o.uid], []).append(o)
    assert all(packs(o) >= 1 for o in waiting)
    return next(k for k in range(len(by_store) + 1)
                 if any(incoming + sum(packs(o)-1 for key in subset for o in by_store[key]) >= gain
                        for subset in combinations(by_store, k)))


def check_minimum(page, orders, base, proposal, capacity, day, incoming, accounts):
    """Bound the change count by packs, then check the secondary goals by enumeration."""
    panel = page.locator("#minimum")
    gain = len(proposal) - len(base)
    if incoming >= gain:
        assert panel.is_hidden()
        return 0
    assert panel.is_visible()
    if not panel.evaluate("el => el.open"):
        panel.locator("summary").click()

    def packs(o):
        return o.needs.get("PART001", 0)

    assert sum(map(packs, base)) == capacity["PART001"]
    movable = [o for o in base if o.due.day > day and packs(o)]
    waiting = [o for o in orders if o.due.day > day and o not in base]
    assert min(map(packs, waiting)) == 1
    # Each moved order must itself be replaced. Moving the largest k
    # can net at most sum(packs - 1) extra orders, even before other checks.
    net = incoming
    for minimum, o in enumerate(sorted(movable, key=packs, reverse=True), 1):
        net += packs(o) - 1
        if net >= gain:
            break
    assert net >= gain
    by_id = {o.uid[:8]: o for o in orders}
    assert len(by_id) == len(orders)

    def read_actions(kind):
        return [by_id[s] for s in page.locator("#alternate-" + kind + " code").all_text_contents()]

    deferred, added = read_actions("defer"), read_actions("add")
    assert len(deferred) == minimum and all(o in movable for o in deferred)
    assert len(added) == gain + minimum and all(o in waiting for o in added)
    chosen = [o for o in base if o not in deferred] + added
    assert len(chosen) == len(proposal) == len({o.uid for o in chosen})
    for part, qty in capacity.items():
        assert sum(o.needs.get(part, 0) for o in chosen) <= qty + (incoming if part == "PART001" else 0)

    # Unlike the browser, enumerate each possible set of displaced bookings.
    # For additions, try each distribution of pack sizes, taking the highest
    # basket and cent totals within each size. All other parts are abundant.
    assert all(p == "PART001" or sum(o.needs.get(p, 0) for o in orders) <= qty
               for p, qty in capacity.items())
    groups = [sorted((o for o in waiting if packs(o) == size),
                     key=lambda o: (o.baskets, o.cents), reverse=True)
              for size in sorted(set(map(packs, waiting)))]

    def options(i, need, budget):
        if not need:
            yield []
        elif i < len(groups) and packs(groups[i][0]) * need <= budget:
            for n in range(min(len(groups[i]), need) + 1):
                group = groups[i][:n]
                for tail in options(i + 1, need - n, budget - sum(map(packs, group))):
                    yield group + tail

    optimum = max(reserve.totals([o for o in base if o not in lost] + add)
                  for lost in combinations(movable, minimum)
                  for add in options(0, gain + minimum, incoming + sum(map(packs, lost))))
    total, baskets, cents = reserve.totals(chosen)
    assert (total, baskets, cents) == optimum
    suffix = "deferral" if minimum == 1 else "deferrals"
    assert panel.locator("summary").inner_text() == f"Reach {total} orders with {minimum} {suffix}"
    assert page.locator("#keep-count").inner_text() == (
        f"Keep {len(base) - minimum} of {len(base)} original bookings and add {len(added)} orders.")
    assert page.locator("#mix").inner_text() == (
        f"{baskets} baskets · ${cents/100:,.2f} · {sum(map(packs, chosen))} packs used")

    floor = customer_bound(movable, waiting, incoming, gain, accounts, packs)
    owners, names = accounts

    def owner(o):
        return owners[o.uid]

    def check_contacts(lost):
        n = len({owner(o) for o in lost})
        assert n >= floor
        label = f"{n} customer{'s' if n != 1 else ''} to contact"
        if n == floor:
            label += " · Fewest possible at this order count"
        assert page.locator("#call-count").inner_text() == label
        assert page.locator("#alternate-defer .store").all_text_contents() == [names[owner(o)] for o in lost]
        return n

    button = page.locator("#combine-calls")
    assert button.get_attribute("aria-pressed") == "false"
    if check_contacts(deferred) == floor:
        assert page.locator("#swap").is_hidden()
    else:
        assert page.locator("#swap").is_visible()
        assert (day, incoming, floor) == (14, 2, 2)
        assert "3 customers → 2 customers" in page.locator("#swap-note").inner_text()
        assert "-$69.98" in page.locator("#swap-note").inner_text()
        button.click()
        assert button.get_attribute("aria-pressed") == "true"
        changed = read_actions("defer")
        assert check_contacts(changed) == floor
        assert len(changed) == minimum and len({o.uid for o in changed}) == minimum
        assert all(o in movable for o in changed) and read_actions("add") == added
        new_mix = [o for o in base if o not in changed] + added
        assert all(sum(o.needs.get(part, 0) for o in new_mix) <= qty + (incoming if part == "PART001" else 0)
                   for part, qty in capacity.items())
        best_at_floor = max(reserve.totals([o for o in base if o not in lost] + group)
                            for lost in combinations(movable, minimum) if len({owner(o) for o in lost}) == floor
                            for group in options(0, gain + minimum, incoming + sum(map(packs, lost))))
        assert reserve.totals(new_mix) == best_at_floor == (89, 180, 901320)
        assert page.locator("#mix").inner_text() == "180 baskets · $9,013.20 · 72 packs used"
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        button.click()
        assert read_actions("defer") == deferred and read_actions("add") == added
        assert check_contacts(deferred) == 3
        assert page.locator("#mix").inner_text() == "182 baskets · $9,083.18 · 72 packs used"
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    return 1


def check_arrival(page, orders, base, proposal, capacity, day, accounts):
    """Retain all previous one-pack benchmarks alongside the full receipt tests."""
    extra = [o for o in orders if o in proposal and o not in base]
    if not extra:
        assert page.locator("#arrival").is_visible()
        assert page.locator("#earliest").is_hidden()
        return 0, 0
    slider = page.locator("#packs")
    assert slider.is_visible()
    assert slider.input_value() == str(len(proposal) - len(base))
    assert int(slider.get_attribute("max")) >= len(extra)
    assert all(o.needs["PART001"] == 1 for o in extra)
    page.locator("#added-list summary").click()
    slider.press("Home")
    alternatives = 0
    for n in range(len(extra) + 1):
        if n:
            slider.press("ArrowRight")
        assert slider.input_value() == str(n)
        alternatives += check_minimum(page, orders, base, proposal, capacity, day, n, accounts)
        selected = base + extra[:n]
        for part, stock in capacity.items():
            used = sum(o.needs.get(part, 0) for o in selected)
            if part == "PART001":
                assert used == stock + n
            else:
                assert used <= stock
        total, baskets, cents = reserve.totals(selected)
        if n:
            assert page.locator("#earliest-summary").inner_text() == (
                f"Earlier one-pack orders first · {baskets} baskets · ${cents/100:,.2f}")
            assert page.locator("#earliest-ids").text_content() == " · ".join(o.uid[:8] for o in extra[:n])
        chosen = set(page.locator("#included").inner_text().split(" · "))
        additions = [o for o in orders if o.uid[:8] in chosen]
        assert len(additions) == n and not any(o in base for o in additions)
        assert reserve.totals(base + additions) >= (total, baskets, cents)
        assert f"Keep all {len(base)} original bookings." in page.locator("#change").inner_text()
    # Leave the maximum forecast selected while verifying both live-stock CSVs.
    slider.press("End")
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    return len(extra) + 1, alternatives


def scheduled_rows(plan, bins):
    """Rebuild each day's available inventory independently, then run single-day FEFO."""
    dates = {o.uid: max(reserve.SNAPSHOT, o.due) for o in plan}
    left = {uid: int(q) for group in bins.values() for _, uid, q in group}
    for day in sorted(set(dates.values())):
        cutoff = day + timedelta(days=21)
        eligible = {part: [(exp, lot, left[lot]) for exp, lot, _ in group
                           if left[lot] > 0 and date.fromisoformat(exp[:10]) > cutoff]
                    for part, group in bins.items()}
        today = [o for o in plan if dates[o.uid] == day]
        for order, part, lot, qty, expiry in reserve.picks(today, eligible):
            left[lot] -= int(qty)
            remaining = (date.fromisoformat(expiry[:10]) - day).days
            assert left[lot] >= 0 and remaining > 21
            yield order, part, lot, qty, expiry, day.isoformat(), str(remaining)


def check_handoff(page, data, bins, orders, base, proposal, day, hold):
    """Check the customer grouping and both exports with the slider at maximum."""
    panel = page.locator("#handoff")
    if len(proposal) == len(base):
        assert panel.is_hidden()
        return 0, 0
    assert not panel.evaluate("el => el.open")
    assert page.locator("#strategy").input_value() == "proposal"
    customers = {r["ID"]: r["Name"] for r in reserve.rows(data, "customers")}
    accounts = {r["ID"]: r["CustomerId"] for r in reserve.rows(data, "salesOrders")}
    # check_minimum independently proved the zero-delivery choice by enumeration.
    slider = page.locator("#packs")
    slider.press("Home")
    ids = set(page.locator("#alternate-add code, #alternate-defer code").all_text_contents())
    alternative = [o for o in orders if (o in base) != (o.uid[:8] in ids)]
    slider.press("End")
    panel.locator("summary").click()

    def exported(button, key):
        # Pace the batch of CSV checks. Chromium drops downloads in tight bursts.
        time.sleep(0.20)
        with page.expect_download() as info:
            page.locator(button).click()
        assert info.value.suggested_filename == f"review-{key}-dec{day}-{hold[:8] or 'all'}.csv"
        with info.value.path().open(newline="", encoding="utf-8") as f:
            return list(csv.reader(f))

    exports, allocations = 0, 0
    for key, chosen in [("proposal", proposal), ("fewest", alternative)]:
        page.select_option("#strategy", key)
        groups = {}
        for o in base:
            if o not in chosen:
                assert o.due.day > day
                groups.setdefault(accounts[o.uid], []).append(o)
        n, baskets, cents = reserve.totals(chosen)
        assert n == len(proposal)
        assert page.locator("#route-cost").inner_text() == f"{n} orders · {baskets} baskets · ${cents/100:,.2f} covered"
        lost = sum(map(len, groups.values()))
        if day == 14 and not hold:
            assert (len(groups), lost) == ((6, 7) if key == "proposal" else (4, 5))
            assert len(groups["CUST003"]) == 2
        cards = page.locator("#accounts article")
        assert cards.count() == len(groups)
        contacts = [["customer_id", "customer", "order", "committed_ship_date", "baskets", "order_usd"]]
        for i, (account, rows) in enumerate(groups.items()):
            card = cards.nth(i)
            assert card.locator("h3").inner_text() == customers[account]
            assert card.locator("code").all_text_contents() == [account] + [o.uid[:8] for o in rows]
            for o in rows:
                contacts.append([account, customers[account], o.uid, o.due.isoformat(),
                                 str(o.baskets), f"{o.cents/100:.2f}"])
        assert exported("#callbacks", key + "-customers") == contacts
        moves = exported("#route-picks", key + "-by-ship-date")
        assert moves[0] == ["order", "part", "lot", "quantity", "expires", "pick_date", "days_left"]
        assert list(map(tuple, moves[1:])) == list(scheduled_rows(chosen, bins))
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        allocations += len(moves) - 1
        exports += 2
        if day == 14 and not hold:
            # The alternative is a forecast. Neither real CSV may acquire
            # the two simulated packs or the customer's hypothetical delay.
            page.locator("#compare-calls").click()
            page.locator("#combine-calls").click()
            assert page.locator("#combine-calls").get_attribute("aria-pressed") == "true"
            assert exported("#callbacks", key + "-customers") == contacts
            assert exported("#route-picks", key + "-by-ship-date") == moves
            slider.press("End")
            assert panel.is_visible() and page.locator("#minimum").is_hidden()
            exports += 2
    return exports, allocations


def check_timing(page, bins, base, proposal, verify_csv):
    draws = downloads = 0
    dates = {o.uid: max(reserve.SNAPSHOT, o.due) for o in proposal}
    at_risk = {uid for uid, _, _, _, expiry in reserve.picks(proposal, bins)
               if date.fromisoformat(expiry[:10]) <= dates[uid] + timedelta(days=21)}
    assert page.locator("#shelf-title").inner_text().startswith(f"{len(at_risk)} of {len(proposal)} ")
    page.select_option("#schedule", "due")
    assert page.locator("#shelf-title").inner_text().startswith(f"All {len(proposal)} ")
    assert page.evaluate("document.body.scrollWidth <= innerWidth")
    for key, plan, button in [("base", base, "#before"), ("proposal", proposal, "#after")]:
        expected = list(scheduled_rows(plan, bins))
        actual = page.evaluate("(key) => state[key+'Picks']", key)
        assert [tuple(map(str, row)) for row in actual] == [r[:5] for r in expected]
        draws += len(expected)
        if verify_csv:
            with page.expect_download() as info:
                page.locator(button).click()
            assert "-by-ship-date-" in info.value.suggested_filename
            with info.value.path().open(newline="") as f:
                reader = csv.reader(f)
                assert next(reader) == ["order", "part", "lot", "quantity", "expires", "pick_date", "days_left"]
                assert list(map(tuple, reader)) == expected
            downloads += 1
    page.select_option("#schedule", "today")
    return draws, downloads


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
    accounts = ({r["ID"]: r["CustomerId"] for r in reserve.rows(data, "salesOrders")},
                {r["ID"]: r["Name"] for r in reserve.rows(data, "customers")})
    days = [14, 15, 16]
    holds = [""] + [lot[1] for lot in lots["PART001"]]
    weights = json.loads(reserve.POLICY.read_text())
    plans = draws = downloads = forecasts = alternatives = 0
    scheduled_draws = scheduled_downloads = 0
    handoff_files = handoff_draws = 0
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
            example = page.locator("#compare-calls")
            if day == 14 and not hold:
                example.click()
                assert page.input_value("#packs") == "2"
                assert page.locator("#minimum").evaluate("e => e.open")
                assert page.evaluate("document.activeElement.id") == "combine-calls"
                page.keyboard.press("Space")
                assert "2 customers" in page.locator("#call-count").inner_text()
                page.locator("#reset").click()
                assert page.input_value("#packs") == "7"
                assert page.locator("#minimum").is_hidden()
            else:
                assert example.is_hidden()
            positions, swaps = check_arrival(page, orders, base, proposal, capacity, day, accounts)
            forecasts += positions
            alternatives += swaps
            files, moves = check_handoff(page, data, bins, orders, base, proposal, day, hold)
            handoff_files += files
            handoff_draws += moves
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
            n, files = check_timing(page, bins, base, proposal, (day, hold) in [(14, ""), (15, holds[1])])
            scheduled_draws += n
            scheduled_downloads += files
    page.locator("#reset").click()
    assert "67 of 89 " in page.locator("#shelf-title").inner_text()
    page.locator("#example").click()
    assert "1c9129bd" in page.locator("#proposal").inner_text()
    page.locator("#close").click()
    page.locator("#schedule").press("o")  # Native select type-ahead on macOS and Linux.
    page.locator("#example").click()
    assert "Pick Dec 12" in page.locator("#brief").inner_text()
    assert "a19888ce" in page.locator("#proposal").inner_text()
    assert "28 days left" in page.locator("#proposal").inner_text()
    page.locator("#close").click()
    page.select_option("#day", "15")
    assert page.locator("#schedule").input_value() == "due"
    page.locator("#reset").click()
    assert page.locator("#schedule").input_value() == "today"
    # A short component must suppress the scheduled list, never export partial orders.
    assert page.evaluate("picks([{id:'x', day:24, needs:{PART004:91}}], '', true) === null")
    assert page.locator("#results strong").all_text_contents() == ["89", "182", "$9,058.18"]
    assert page.locator("#packs").input_value() == "7"
    assert page.locator("#projected").inner_text() == "89 orders · 182 baskets · $9,088.18"
    assert not page.locator("#added-list").evaluate("el => el.open")
    assert page.locator("#minimum").is_hidden()
    assert page.locator("#shortage-hint").is_visible()
    assert alternatives == 21 and handoff_files == 36
    assert not failures, failures
    return dict(scenarios=plans//2, forecasts=forecasts, alternatives=alternatives, plans=plans, allocations=draws,
                downloads=downloads, scheduledAllocations=scheduled_draws,
                scheduledDownloads=scheduled_downloads, handoffDownloads=handoff_files,
                handoffAllocations=handoff_draws, errors=failures)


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
