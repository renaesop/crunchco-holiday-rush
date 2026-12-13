"""Whole-order reservations for a single packing day. No inventory writes."""
import csv
from collections import Counter, defaultdict, deque
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

SNAPSHOT = date(2026, 12, 11)
PROTECT = date(2026, 12, 14)
CUTOFF = date(2026, 12, 24)
SITE = "LOC-WARE-001"
POLICY = Path(__file__).with_name("policy.json")


class Order(NamedTuple):
    due: date
    placed: date
    uid: str
    cents: int
    baskets: int
    needs: dict


def rows(directory, name):
    with (Path(directory) / (name + ".csv")).open(encoding="utf-8-sig", newline="") as source:
        yield from csv.DictReader(source)


def cents(value):
    n = Decimal(value) * 100
    # Some snapshot headers serialize 124.98 as 124.97999999999999.
    if n < 0 or abs(n - round(n)) > Decimal("0.000001"):
        raise ValueError("Invalid order amount")
    return round(n)


def orders(directory, status):
    kits = defaultdict(dict)
    for r in rows(directory, "BOM"):
        kit, part, qty = r["ProductId"], r["ItemId"], int(r["Quantity"])
        if (r["Is Alternate"] != "NO" or r["Parent Item Id"] or
                r["Unit of Measure"] != "EACH" or part in kits[kit] or qty <= 0):
            raise ValueError("Expected a flat, unambiguous bill of materials")
        kits[kit][part] = qty
    selected = {}
    for r in rows(directory, "salesOrders"):
        if r["Status"] != status:
            continue
        uid = r["ID"]
        if (uid in selected or r["ValueCurrency"] != "USD" or r["Type"] != "Sales"
                or date.fromisoformat(r["PlacedDate"]) > SNAPSHOT):
            raise ValueError("Unexpected order: " + uid)
        selected[uid] = r
    demand = defaultdict(Counter)
    value, quantity, seen = Counter(), Counter(), set()
    for r in rows(directory, "salesOrderLines"):
        uid = r["OrderId"]
        if uid not in selected:
            continue
        sku, qty = r["ProductId"], int(r["Quantity"])
        if (r["ID"] in seen or r["UoM"].upper() != "EACH" or r["Status"] != "Active"
                or r["Currency"] != "USD" or sku not in kits or qty <= 0):
            raise ValueError("Unexpected line: " + r["ID"])
        seen.add(r["ID"])
        value[uid] += cents(r["Value"])
        quantity[uid] += qty
        demand[uid].update({part: n * qty for part, n in kits[sku].items()})
    result = []
    for uid, r in selected.items():
        if quantity[uid] == 0 or value[uid] != cents(r["OrderValue"]):
            raise ValueError("Incomplete order: " + uid)
        result.append(Order(date.fromisoformat(r["CommittedShipDate"]),
                            date.fromisoformat(r["PlacedDate"]), uid,
                            value[uid], quantity[uid], dict(demand[uid])))
    return sorted(result)


def safe_lots(records):
    """Normalize SCO or CSV rows. Day 21 remains excluded through midnight."""
    lots = defaultdict(list)
    seen = set()
    for part, uid, qty, expiration in records:
        qty = Decimal(str(qty))
        expiry = str(expiration)
        if qty <= 0 or not expiration or date.fromisoformat(expiry[:10]) <= SNAPSHOT + timedelta(days=21):
            continue
        if uid in seen:
            raise ValueError("Duplicate lot: " + uid)
        seen.add(uid)
        lots[part].append((expiry, uid, qty))
    return {part: sorted(group) for part, group in lots.items()}


def csv_lots(directory):
    return safe_lots((r["ProductId"], r["id"], r["Quantity"], r["ExpirationDate"])
                     for r in rows(directory, "productInventory")
                     if r["LocationId"] == SITE and r["UoM"].upper() == "EACH")


def capacity(lots):
    return {part: int(sum(q for _, _, q in group)) for part, group in lots.items()}


def validate(weights):
    if (type(weights) is not list or len(weights) != 4 or
            any(type(w) is not int or not 0 <= w <= 100 for w in weights)):
        raise ValueError("Expected [scarcity, baskets, value, urgency] in 0..100")
    return weights


def fifo(queue, remaining):
    accepted = []
    for order in queue:
        if all(remaining.get(p, 0) >= n for p, n in order.needs.items()):
            for p, n in order.needs.items():
                remaining[p] -= n
            accepted.append(order)
    return accepted


def totals(accepted):
    return len(accepted), sum(o.baskets for o in accepted), sum(o.cents for o in accepted)


def prepare(queue, available, lock):
    """Fix the urgent prefix in date order, then price pressure on the remaining stock."""
    queue = sorted(queue)
    remaining = available.copy()
    fixed = fifo(queue[:lock], remaining)
    rest = queue[lock:]
    demand = Counter()
    for order in rest:
        demand.update(order.needs)
    # Fraction of demand uncovered. No penalty for a part in ample supply.
    pressure = {p: max(0, (n - remaining.get(p, 0)) * 1000 // n) for p, n in demand.items()}
    features = []
    for o in rest:
        cost = sum(n * pressure[p] for p, n in o.needs.items())
        days = (o.due - rest[0].due).days
        features.append((o, cost, 1000 * o.baskets, o.cents // 5, 100 * days))
    return fixed, remaining, features


def choose(problem, weights):
    fixed, remaining, features = problem
    scarcity, size, value, urgency = validate(weights)
    def rank(f):
        _, cost, count, price, days = f
        return scarcity * cost - size * count - value * price + urgency * days
    # Stable ties inherit committed date, placement date, then ID.
    return fixed + fifo((f[0] for f in sorted(features, key=rank)), remaining.copy())


def compare(queue, lots, weights, protect=PROTECT):
    problem = prepare(queue, capacity(lots), sum(o.due <= protect for o in queue))
    base = choose(problem, [0, 0, 0, 0])
    candidate = choose(problem, weights)
    old, new = totals(base), totals(candidate)
    # A supervisor must approve any customer swaps. Fall back if any service total drops.
    use = all(n >= b for b, n in zip(old, new)) and old != new
    return base, candidate if use else base, use


def picks(accepted, lots):
    """Allocate FEFO after the whole-order decision, never mutating the input lots."""
    left = {p: deque(group) for p, group in lots.items()}
    for o in sorted(accepted):
        for part, qty in sorted(o.needs.items()):
            while qty:
                if not left.get(part):
                    raise ValueError("Insufficient " + part + " for " + o.uid)
                expiry, lot, units = left[part].popleft()
                take = min(units, qty)
                yield o.uid, part, lot, format(Decimal(take).normalize(), 'f'), expiry
                qty -= take
                if units > take:
                    left[part].appendleft((expiry, lot, units - take))
