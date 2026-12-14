"""Audit a generated wave against independent CSV arithmetic and a 0/1 optimum.

Run with the original contest dataset and either the IRIS or local export directory.
No imports from the planner. The certificate applies only to this pinned snapshot.
"""
import csv
import json
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        return list(csv.DictReader(source))


def snapshot(data):
    headers = {r["ID"]: r for r in read(data / "salesOrders.csv")
               if r["Status"] == "Open" and r["CommittedShipDate"] <= "2026-12-24"}
    assert len(headers) == 146
    assert not any(r["OrderId"] in headers for r in read(data / "salesShipmentLines.csv"))
    kits = defaultdict(list)
    for r in read(data / "BOM.csv"):
        kits[r["ProductId"]].append((r["ItemId"], int(r["Quantity"])))
    required = defaultdict(Counter)
    values, baskets = Counter(), Counter()
    for r in read(data / "salesOrderLines.csv"):
        uid = r["OrderId"]
        if uid in headers:
            q = int(r["Quantity"])
            baskets[uid] += q
            values[uid] += round(Decimal(r["Value"]) * 100)
            for item, size in kits[r["ProductId"]]:
                required[uid][item] += size * q
    stock, lots = Counter(), {}
    for r in read(data / "productInventory.csv"):
        if (r["LocationId"] == "LOC-WARE-001" and r["UoM"].upper() == "EACH"
                and r["ExpirationDate"] >= "2027-01-02" and Decimal(r["Quantity"]) > 0):
            lots[r["id"]] = (r["ProductId"], r["ExpirationDate"], Decimal(r["Quantity"]))
            stock[r["ProductId"]] += Decimal(r["Quantity"])

    return headers, required, values, baskets, stock, lots


def check(data, report):
    headers, required, values, baskets, stock, lots = snapshot(data)
    urgent = {uid for uid, r in headers.items() if r["CommittedShipDate"] <= "2026-12-14"}
    assert len(urgent) == 36

    def demand(ids):
        return sum((required[uid] for uid in ids), Counter())

    def score(ids):
        return len(ids), sum(baskets[i] for i in ids), sum(values[i] for i in ids)

    rows = read(report / "decisions.csv")
    assert len(rows) == len(headers) and {r["order"] for r in rows} == set(headers)
    for r in rows:
        uid = r["order"]
        assert int(r["cents"]) == values[uid] and int(r["baskets"]) == baskets[uid]
        assert r["due"] == headers[uid]["CommittedShipDate"]
        assert (r["protected"] == "True") == (uid in urgent)
        assert int(r["candy"]) == required[uid]["PART001"]
        assert r["action"] in {"Keep", "Add", "Defer", "Wait"}
    summary = json.loads((report / "summary.json").read_text())
    plans = {}
    for name, action in (("priority", "Defer"), ("proposal", "Add")):
        chosen = {r["order"] for r in rows if r["action"] in {"Keep", action}}
        assert urgent <= chosen
        plans[name] = chosen
        available = {k: lot[2] for k, lot in lots.items()}
        taken = defaultdict(Counter)
        moves = read(report / (name + ".csv"))
        for pick in moves:
            uid, part, lot = pick["order"], pick["part"], pick["lot"]
            amount = Decimal(pick["quantity"])
            assert 0 < amount <= available[lot]
            assert lots[lot][:2] == (part, pick["expires"])
            earliest = min((e, k) for k, (p, e, _) in lots.items() if p == part and available[k])
            assert earliest == (pick["expires"], lot)
            available[lot] -= amount
            taken[uid][part] += amount
        assert set(taken) == chosen and all(taken[i] == required[i] for i in chosen)
        n, b, v = score(chosen)
        assert summary[name] == dict(orders=n, baskets=b, cents=v, picks=len(moves))

    by_date, proposed = plans["priority"], plans["proposal"]
    remaining, accepted = stock.copy(), set()
    for uid in sorted(headers, key=lambda i: (headers[i]["CommittedShipDate"], headers[i]["PlacedDate"], i)):
        if not required[uid] - remaining:
            remaining.subtract(required[uid])
            accepted.add(uid)
    assert by_date == accepted
    assert summary["extraToAvoidDeferrals"] == dict(demand(by_date | proposed) - stock) == {"PART001": 14}
    assert summary["extraToCoverAll"] == dict(demand(headers) - stock) == {"PART001": 129}
    assert summary["deferred"] == len(by_date - proposed) == 7
    assert summary["newlyCovered"] == len(proposed - by_date) == 14
    # Every tick in the no-displacement control must be feasible independently.
    additions = [r["order"] for r in rows if r["action"] == "Add"]
    assert additions == sorted(proposed - by_date, key=lambda uid: (
        headers[uid]["CommittedShipDate"], headers[uid]["PlacedDate"], uid))
    assert all(required[uid]["PART001"] == 1 for uid in additions)
    assert stock["PART001"] == demand(by_date)["PART001"]
    for packs in range(len(additions) + 1):
        held = by_date.union(additions[:packs])
        assert urgent <= held and len(held) == 82 + packs
        assert demand(held) - stock == +Counter(PART001=packs)
        if packs == 7:
            assert score(held) == (89, 179, 892321)
        if packs == 14:
            assert score(held) == (96, 196, 974804)
    print("Verified all 15 replenishment settings against the original bills of materials.")
    # Only candy binds even if all requests are filled. With the urgent prefix
    # protected, DP over the remaining 15 packs is an exact lexicographic bound.
    budget = int(stock["PART001"] - demand(urgent)["PART001"])
    assert budget == 15
    best = {0: score(urgent)}
    for uid in sorted(set(headers) - urgent):
        for used, (n, b, v) in list(best.items()):
            need = used + required[uid]["PART001"]
            if need <= budget:
                best[need] = max(best.get(need, (0, 0, 0)), (n + 1, b + baskets[uid], v + values[uid]))
    assert score(proposed) == max(best.values()) == (89, 182, 905818)
    print("Verified complete orders, FEFO, safe stock, protected IDs and exact optimum:", max(best.values()))


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O to enable assertions")
    check(Path(sys.argv[1]), Path(sys.argv[2]))
