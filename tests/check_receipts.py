"""Check the public receipt forecast against the pinned CSVs, without using its solver."""
import argparse
import csv
import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory

from playwright.sync_api import sync_playwright

from check_demo import ROOT, reserve
from wave import export

CANDY, COOKIE = "PART001", "PART004"


def shipped(o):
    return max(o.due, reserve.SNAPSHOT)


def needs(rows, part):
    return sum(o.needs.get(part, 0) for o in rows)


@lru_cache(maxsize=6)
def optimum(items, allowance):
    # Independent forward knapsack, tracking actual gingerbread consumption.
    # In this snapshot the only binding cookie constraint is Dec 14 and
    # every candidate ships on or after that date. Prove both below.
    states = {(0, 0): (0, 0, 0, 0)}
    for candy, cookies, baskets, cents, day in items:
        for (c, g), (count, units, amount, dates) in list(states.items()):
            key = c + candy, g + cookies
            if key[1] <= allowance:
                value = count + 1, units + baskets, amount + cents, dates - day
                if value > states.get(key, ()):
                    states[key] = value
    best = [()] * (sum(row[0] for row in items) + 1)
    for (c, _), score in states.items():
        best[c] = max(best[c], (*score[:3], -c, score[3]))
    for n in range(1, len(best)):
        best[n] = max(best[n], best[n-1])
    return best


def reference(base, flex, bins):
    pool = base + flex
    assert needs(base, CANDY) == reserve.capacity(bins)[CANDY]
    assert all(exp[:10] > (reserve.CUTOFF + timedelta(days=21)).isoformat()
               for exp, _, _ in bins[CANDY])
    gaps = {}
    for day in sorted({shipped(o) for o in pool}):
        suffix = [o for o in pool if shipped(o) >= day]
        for part in bins.keys() - {CANDY}:
            usable = sum(int(n) for exp, _, n in bins[part]
                         if date.fromisoformat(exp[:10]) > day + timedelta(days=21))
            if needs(suffix, part) > usable:
                gaps[day, part] = needs(suffix, part) - usable
    assert set(gaps) == {(reserve.PROTECT, COOKIE)}
    assert all(o.due > reserve.PROTECT for o in flex)
    deficit = gaps[reserve.PROTECT, COOKIE]
    items = tuple((o.needs[CANDY], o.needs.get(COOKIE, 0), o.baskets, o.cents, o.due.day) for o in flex)
    return optimum(items, needs(flex, COOKIE) - deficit), deficit


def simulate(queue, bins, budget):
    # Walk each physical lot in FEFO order. Only candy has a forecast balance.
    stock = {p: [[date.fromisoformat(exp[:10]), int(q)] for exp, _, q in reversed(group)]
             for p, group in bins.items()}
    for o in sorted(queue):
        cutoff = shipped(o) + timedelta(days=21)
        for part, units in o.needs.items():
            lots = stock[part]
            while lots and units:
                if lots[-1][0] <= cutoff:
                    lots.pop()
                    continue
                take = min(units, lots[-1][1])
                lots[-1][1] -= take
                units -= take
                if not lots[-1][1]:
                    lots.pop()
            if units:
                assert part == CANDY
                budget -= units
                assert budget >= 0
    return budget


def small_cases(page):
    """Exhaust all subsets under staggered expiration dates and distinct shortages."""
    from itertools import product
    from random import Random

    rng = Random(20261211)
    fixtures, expected = [], []
    for _ in range(48):
        rows = [dict(id=i, day=15+i, baskets=rng.randint(1, 4), cents=rng.randint(1, 500),
                     needs={CANDY:rng.randint(1, 3), COOKIE:rng.randint(0, 3)}) for i in range(7)]
        stock = [["2027-01-06", "a", 3], ["2027-01-08", "b", 4], ["2027-01-20", "c", rng.randint(1, 12)]]
        fixtures.append([rows, {CANDY:[["2027-01-31", "x", 1]], COOKIE:stock}])
        best = [()] * sum(r["needs"][CANDY] for r in rows)
        for mask in product((0, 1), repeat=len(rows)):
            chosen = [r for r, bit in zip(rows, mask) if bit]
            units = [int(s[2]) for s in stock]
            for r in chosen:
                left = r["needs"][COOKIE]
                for i, (expiry, _, _) in enumerate(stock):
                    if (date.fromisoformat(expiry) - date(2026,12,r["day"])).days > 21:
                        take = min(units[i], left)
                        units[i] -= take
                        left -= take
                if left:
                    break
            else:
                cost = sum(r["needs"][CANDY] for r in chosen)
                value = (len(chosen), sum(r["baskets"] for r in chosen), sum(r["cents"] for r in chosen),
                         -cost, -sum(r["day"] for r in chosen))
                i = max(0, cost-1)
                best[i] = max(best[i], value)
        for i in range(1, len(best)):
            best[i] = max(best[i-1], best[i])
        expected.append([list(s) for s in best])
    actual = page.evaluate("""tests => tests.map(([rows,lots]) => {
        const plan = {day:14,base:[],stock:{PART001:1}};
        const curve = receiptCurve(rows,lots,plan);
        return Array.from({length:curve.maximum+1}, (_,n) => {
            const {added} = curve.at(n);
            return [...stats(added),-sum(added,o=>o.needs.PART001),-sum(added,o=>o.day)];
        });
    })""", fixtures)
    assert actual == expected
    assert page.evaluate("""() => {
      const o = {day:17,needs:{PART001:1,A:2,B:2}}, p = {day:14,base:[],stock:{PART001:1}};
      const bins = {PART001:[["2027-01-09","x",1]], A:[["2027-01-10","a",1]], B:[["2027-01-10","b",1]]};
      if (receiptCurve([o],bins,p) !== null) return false;
      bins.A[0][2] = 2;
      bins.PART001[0][0] = "2027-01-07";
      return receiptCurve([o],bins,p) === null;
    }""")
    return len(fixtures)


def review_sheet(page, data):
    """Test the Embedded Python report with the same inputs, including full IDs."""
    lots = reserve.csv_lots(data)
    inbox = reserve.orders(data, "Open")
    orders = [o for o in inbox if o.due <= reserve.CUTOFF]
    base = reserve.fifo(orders, reserve.capacity(lots))
    flex = [o for o in orders if o not in base]
    lookup = {o.uid: o for o in flex}
    expected, _ = reference(base, flex, lots)
    with TemporaryDirectory() as tmp:
        report = Path(tmp)
        export(inbox, lots, report)
        page.goto((report / "index.html").as_uri())
        page.click("#hold")
        assert page.locator("#optimize").is_checked()
        assert page.input_value("#packs") == "7"
        assert page.locator("#files").is_hidden()
        results = page.locator("#packs").evaluate("""slider => {
          const ids = action => Array.from(document.querySelectorAll("tr."+action),tr=>tr.cells[2].textContent);
          return Array.from({length: Number(slider.max)+1}, (_,n) => {
            slider.value = n;
            slider.dispatchEvent(new Event("input"));
            return [ids("Keep"), ids("Add"), ids("Wait"), Array.from(
              document.querySelectorAll("#metrics strong"),el=>el.textContent)];
          });
        }""")
        assert len(results) == len(expected)
        for n, (keep, added, wait, metrics) in enumerate(results):
            assert sorted(keep) == sorted(o.uid for o in base)
            assert sorted(added + wait) == sorted(lookup)
            chosen = [lookup[uid] for uid in added]
            assert (*reserve.totals(chosen), -needs(chosen,CANDY),
                    -sum(o.due.day for o in chosen)) == expected[n]
            count, baskets, cents = reserve.totals(base + chosen)
            assert metrics == [str(count), str(baskets), f"${cents/100:,.2f}"]
        page.uncheck("#optimize")
        assert page.input_value("#packs") == "14"
        page.locator("#packs").press("Home")
        for n in range(15):
            if n:
                page.locator("#packs").press("ArrowRight")
            assert page.locator("tr.Add").count() == n
            if n == 7:
                assert page.locator("#metrics strong").all_text_contents() == ["89", "179", "$8,923.21"]
        page.click("#swap")
        assert page.locator("#files").is_visible()
        assert page.locator("#metrics strong").all_text_contents() == ["89", "182", "$9,058.18"]
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
    return len(results)


def check(page, data, url):
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(url, timeout=45000, wait_until="domcontentloaded")
    if (url.startswith("https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/") and
            page.title() == "External Content Notice | rawgit.hack"):
        page.get_by_text("Open the page", exact=True).click()
    page.wait_for_selector("#ceiling")
    orders = [o for o in reserve.orders(data, "Open") if o.due <= reserve.CUTOFF]
    lots = reserve.csv_lots(data)
    seen, cases, examples = 0, 0, {}
    for day in (14, 15, 16):
        page.select_option("#day", str(day))
        for hold in [""] + [uid for _, uid, _ in lots[CANDY]]:
            page.select_option("#lot", hold)
            bins = dict(lots, PART001=[x for x in lots[CANDY] if x[1] != hold])
            base = reserve.fifo(orders, reserve.capacity(bins))
            flex = [o for o in orders if o not in base and o.due.day > day]
            lookup = {o.uid[:8]: o for o in flex}
            assert len(lookup) == len(flex)
            expected, gap = reference(base, flex, bins)
            outputs = page.locator("#packs").evaluate("""slider => {
              const text = id => document.getElementById(id).textContent;
              return Array.from({length: Number(slider.max)+1}, (_,n) => {
                slider.value = n;
                slider.dispatchEvent(new Event("input"));
                return [text("projected"),text("included"),text("receipt-use"),
                        document.getElementById("constraint").hidden];
              });
            }""")
            assert len(outputs) == len(expected)
            for n, (label, ids, usage, hidden) in enumerate(outputs):
                added = [lookup[x] for x in ids.split(" · ")] if n else []
                assert added == sorted(added) and len({o.uid for o in added}) == len(added)
                used = needs(added, CANDY)
                assert (*reserve.totals(added), -used, -sum(o.due.day for o in added)) == expected[n]
                assert simulate(base + added, bins, n) == n - used
                count, baskets, cents = reserve.totals(base + added)
                assert label == f"{count} orders · {baskets} baskets · ${cents/100:,.2f}"
                assert usage.startswith(f"{used} of {n} extra packs needed.")
                assert hidden == (len(added) < expected[-1][0])
                if day == 14 and not hold and n in (0, 7, 14, 25, 121, 122, 126, 129):
                    examples[n] = [count, baskets, cents, used]
                seen += 1
            assert f"{gap} more packs" in page.locator("#constraint").inner_text()
            page.click("#ceiling")
            minimum = next(i for i, s in enumerate(expected) if s[0] == expected[-1][0])
            assert int(page.input_value("#packs")) == minimum
            if minimum != -expected[-1][3]:
                page.click("#full-mix")
                assert int(page.input_value("#packs")) == -expected[-1][3]
            assert page.evaluate("document.body.scrollWidth <= innerWidth")
            cases += 1

    page.click("#reset")
    assert page.input_value("#packs") == "7"
    assert page.locator("#constraint").is_hidden()
    with page.expect_download() as info:
        page.click("#receipt-download")
    with info.value.path().open(newline="") as f:
        rows = list(csv.DictReader(f))
    ids = page.locator("#included").text_content().split(" · ")
    assert len(rows) == len(ids) == 7
    for row, uid in zip(rows, ids):
        o = next(o for o in orders if o.uid == row["order"])
        assert o.uid[:8] == uid
        assert row == dict(forecast_only="ADD", incoming_budget="7", order=o.uid,
                           ship_date=o.due.isoformat(), candy_packs=str(o.needs[CANDY]),
                           baskets=str(o.baskets), value_cents=str(o.cents))
    page.locator("#packs").press("Home")
    assert page.locator("#receipt-download").is_disabled()
    small = small_cases(page)
    review = review_sheet(page, data)
    assert not errors, errors
    return dict(scenarios=cases, budgets=seen, reviewBudgets=review, exhaustiveCases=small,
                examples=examples, forecastCsvRows=len(rows), errors=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("--url", default=(ROOT / "demo/index.html").as_uri())
    args = parser.parse_args()
    with sync_playwright() as api:
        browser = api.chromium.launch()
        for width, height in [(1366, 900), (390, 844)]:
            page = browser.new_page(viewport={"width":width,"height":height}, has_touch=width<500)
            print(width, json.dumps(check(page, args.dataset, args.url)), flush=True)
            page.close()
        browser.close()
