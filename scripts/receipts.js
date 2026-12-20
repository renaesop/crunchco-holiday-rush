// Freeze priority bookings and protected waits. All receipts are a forecast:
// fresh candy available before picking, no other withdrawals or deliveries.
function receiptCurve(orders, lots, plan) {
  const dispatchDay = o => Math.max(11,o.day);
  const eligible = (expiry,day) => Date.parse(expiry.slice(0,10)) > Date.UTC(2026,11,day+21);
  const need = (rows,part) => rows.reduce((sum,o) => sum+(o.needs[part] || 0),0);
  if (!lots.PART001) return null;
  const booked = new Set(plan.base);
  const flexible = orders.filter(o => !booked.has(o) && o.day > plan.day);
  const waiting = orders.length - booked.size - flexible.length;
  const pool = plan.base.concat(flexible);
  const spare = plan.stock.PART001 - need(plan.base,"PART001");
  if (!flexible.length || spare < 0 || pool.some(o =>
      Object.keys(o.needs).some(p => !lots[p]))) return null;
  const last = pool.reduce((a,b) => a.day >= b.day ? a : b);
  // Candy is the budget axis. Reject lots that would also need a date axis.
  if (lots.PART001.some(([expiry,id]) => id !== plan.held && !eligible(expiry,dispatchDay(last))))
    return null;
  const maximum = Math.max(0, need(flexible,"PART001") - spare);

  // For each ship date, all orders from that day onward must fit in lots
  // surviving that day's cutoff. These nested constraints are sufficient
  // because all stock is present up front and earlier picks use FEFO.
  const days = [...new Set(pool.map(dispatchDay))].sort((a,b) => b-a);
  const limits = new Map();
  let part = null, deficit = 0, cutoff;
  for (const day of days) {
    const due = pool.filter(o => dispatchDay(o) >= day);
    for (const p of Object.keys(lots)) {
      if (p === "PART001") continue;
      const safe = lots[p].reduce((total,[expiry,id,n]) =>
        total + (id !== plan.held && eligible(expiry,day) ? n : 0),0);
      const missing = need(due,p) - safe;
      if (missing <= 0) continue;
      if (part && part !== p) return null;  // More than one perishable bottleneck.
      part = p;
      limits.set(day, missing);
      if (missing > deficit) {
        deficit = missing;
        cutoff = day;
      }
    }
  }

  // Reverse-time 0/1 DP. Every rejected order saves perishable units for
  // its suffix. Savings beyond the largest shortfall are interchangeable.
  // Keep the best complete orders, baskets and cents, then conserve candy
  // and prefer earlier commitments. Each state retains a path to full IDs.
  function wins(a,b) {
    if (!b) return true;
    return (a.count-b.count || a.baskets-b.baskets || a.cents-b.cents ||
      b.packs-a.packs || b.days-a.days) > 0;
  }
  const zero = {count:0,baskets:0,cents:0,packs:0,days:0,saved:0};
  let states = new Map([[0, zero]]);
  for (const day of days) {
    for (const o of flexible.filter(x => dispatchDay(x) === day)) {
      const next = new Map();
      const offer = s => {
        const key = s.packs * (deficit + 1) + s.saved;
        if (wins(s,next.get(key))) next.set(key,s);
      };
      for (const s of states.values()) {
        const saved = Math.min(deficit,s.saved + (o.needs[part] || 0));
        offer(saved === s.saved ? s : {...s,saved});
        offer({count:s.count+1, baskets:s.baskets+o.baskets, cents:s.cents+o.cents,
          packs:s.packs+(o.needs.PART001 || 0), days:s.days+o.day, saved:s.saved,
          order:o, prev:s});
      }
      states = next;
    }
    if (limits.has(day)) {
      for (const [key,s] of states) if (s.saved < limits.get(day)) states.delete(key);
    }
  }
  const best = Array(maximum+1);
  for (const s of states.values()) {
    const n = Math.max(0,s.packs-spare);
    if (wins(s,best[n])) best[n] = s;
  }
  if (!best[0]) return null;  // Even the original bookings no longer fit.
  for (let i=1; i<=maximum; i++)
    if (!best[i] || wins(best[i-1],best[i])) best[i] = best[i-1];

  function at(n) {
    const option = best[n];
    const selected = new Set();
    for (let s=option; s.order; s=s.prev) selected.add(s.order);
    return {added:flexible.filter(o => selected.has(o)), used:Math.max(0,option.packs-spare)};
  }
  const limit = best[maximum].count;
  const minimum = best.findIndex(s => s.count === limit);
  return {at, maximum, minimum, waiting, part, deficit, cutoff};
}
