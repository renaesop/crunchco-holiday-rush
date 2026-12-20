"use strict";
const data = /*DATA*/;
const {orders, lots, parts, weights, calls} = data;
const sum = (a, f) => a.reduce((n, x) => n + f(x), 0);
const stats = rows => [rows.length, sum(rows, o => o.baskets), sum(rows, o => o.cents)];
const byPart = f => Object.fromEntries(Object.keys(lots).map(p => [p, f(p)]));
const need = rows => byPart(p => sum(rows, o => o.needs[p] || 0));

// Same ranking, fallback and ties as scripts/reserve.py. Inputs are in ship-date order.
function plan(day, held) {
  const stock = byPart(p => sum(lots[p], ([, id, qty]) => id === held ? 0 : qty));
  function admit(queue, left) {
    return queue.filter(o => {
      const bill = Object.entries(o.needs);
      if (bill.some(([p, q]) => q > left[p])) return false;
      for (const [p, q] of bill) left[p] -= q;
      return true;
    });
  }
  const left = {...stock}, early = orders.filter(o => o.day <= day);
  const fixed = admit(early, left), rest = orders.slice(early.length);
  const demand = need(rest);
  const pressure = byPart(p => demand[p] ? Math.max(0, Math.floor(1000 * (demand[p] - left[p]) / demand[p])) : 0);
  function score(o) {
    const cost = sum(Object.entries(o.needs), ([p,q]) => q * pressure[p]);
    return weights[0] * cost - weights[1] * 1000 * o.baskets - weights[2] * Math.floor(o.cents / 5)
      + weights[3] * 100 * (o.day - rest[0].day);
  }
  const base = fixed.concat(admit(rest, {...left}));
  const ranked = fixed.concat(admit([...rest].sort((a,b) => score(a) - score(b)), {...left}));
  const a = stats(base), b = stats(ranked);
  const use = b.every((n,i) => n >= a[i]) && b.some((n,i) => n > a[i]);
  const proposal = use ? orders.filter(o => ranked.includes(o)) : base;
  const both = orders.filter(o => base.includes(o) || proposal.includes(o));
  const gap = Math.max(0, need(both).PART001 - stock.PART001);
  const label = o => base.includes(o) ? (proposal.includes(o) ? "Keep" : "Defer")
    : (proposal.includes(o) ? "Add" : "Wait");
  return {day, held, base, proposal, gap, label, stock, early, fixed};
}

// Consume whole orders in ship-date order, earliest expiry then lot ID for each part.
const dispatchDay = o => Math.max(11, o.day);
const scheduledDate = o => "2026-12-" + dispatchDay(o);
// Compare calendar dates, independent of the browser's time zone or lot time of day.
const shelfDays = (expiry, o) =>
  (Date.parse(expiry.slice(0, 10)) - Date.parse(scheduledDate(o))) / 86400000;

// Consume a private, expiry-sorted queue. Only inspection reports may display a deficit.
function draw(queue, order, quantity, scheduled, record) {
  let left = quantity;
  while (left && queue.length) {
    const lot = queue[0];
    if (scheduled && shelfDays(lot[0], order) <= 21) {
      queue.shift();
      continue;
    }
    const n = Math.min(left, lot[2]);
    record(lot[1], n, lot[0]);
    lot[2] -= n;
    left -= n;
    if (!lot[2]) queue.shift();
  }
  return left;
}

function picks(accepted, held, scheduled = false) {
  const bins = byPart(p => lots[p].filter(x => x[1] !== held).map(x => [...x]));
  const moves = [];
  for (const o of accepted) for (const [part, quantity] of Object.entries(o.needs)) {
    const left = draw(bins[part], o, quantity, scheduled,
      (lot, n, expiry) => moves.push([o.id, part, lot, n, expiry]));
    if (left) {
      if (scheduled) return null;  // Never export a partially covered plan.
      throw Error("No eligible stock for " + part);
    }
  }
  return moves;
}

const $ = id => document.getElementById(id);
const money = n => (n/100).toLocaleString("en-US", {style:"currency", currency:"USD"});
const short = id => id.slice(0,8);
const actions = ["Defer", "Add", "Keep", "Wait"];
const count = action => orders.filter(o => state.label(o) === action).length;
const node = (tag, text, cls) => {
  const e = document.createElement(tag);
  e.textContent = text;
  if (cls) e.className = cls;
  return e;
};
let state, active;
const orderById = new Map(orders.map(o => [o.id, o]));
function pickTiming() {
  const select = $("schedule");
  const available = state.baseDue && state.proposalDue;
  select.options[1].disabled = !available;
  if (!available) select.value = "today";
  state.scheduled = select.value === "due";
  for (const key of ["base", "proposal"])
    state[key+"Picks"] = state[key+(state.scheduled ? "Due" : "Today")];
  $("timing").dataset.scheduled = String(state.scheduled);
  $("list-title").textContent = state.scheduled ? "Pick lists by ship date" : "Pick lists for Dec 11 only";
  const risk = state.proposalToday.filter(([id,,,,expiry]) => shelfDays(expiry, orderById.get(id)) <= 21);
  const affected = new Set(risk.map(row => row[0])).size;
  const example = $("example");
  example.hidden = !risk.length || !available;
  $("shelf-title").textContent = state.scheduled ?
    "All "+state.proposal.length+" OpenEvolve orders keep at least 22 days of shelf life" :
    affected+" of "+state.proposal.length+" OpenEvolve orders need different lots if you wait";
  $("shelf-note").textContent = !available ?
    "Stock cannot cover both alternatives separately on their ship dates. Use these lists only today." :
    state.scheduled ?
      "Both lists now use the earliest eligible lots on each ship date. Overdue orders go today. No deliveries assumed." :
      "These lots qualify today. Switch to ship dates to recheck both lists against the 21-day cutoff.";
  if (example.hidden) return;
  const [id, part,,, expiry] = risk[0], order = orderById.get(id);
  const end = state.proposalDue.find(row => row[0] === id && row[1] === part)[4];
  example.textContent = "Order "+short(id)+" · "+part+" · "+shelfDays(expiry,order)+
    " days left if delayed → "+shelfDays(end,order)+" with replacement";
  example.onclick = () => details(order);
}
function details(o) {
  $("order").textContent = "Order " + short(o.id);
  $("uid").textContent = o.id;
  $("brief").textContent = data.customers[o.customer] + " · Due Dec " + o.day + " · " + o.baskets + " baskets · " + money(o.cents);
  $("brief").textContent += " · Pick Dec " + (state.scheduled ? dispatchDay(o) : 11);
  for (const key of ["base", "proposal"]) {
    const box = $(key);
    box.replaceChildren();
    const rows = state[key+"Picks"].filter(r => r[0] === o.id);
    if (!rows.length) {
      box.append(node("p", "No stock assigned in this plan."));
      const left = need(state[key]);
      for (const [p,q] of Object.entries(o.needs)) {
        const shortfall = q + left[p] - state.stock[p];
        if (shortfall > 0) box.append(node("p", "Short by " + shortfall + " × " + parts[p], "loss"));
      }
      continue;
    }
    for (const [,p,id,q,t] of rows) {
      const line = node("div", "", "lot");
      line.append(node("b", q + " × " + parts[p]), node("span", "Exp. " + t.slice(0,10) +
        (state.scheduled ? " · " + shelfDays(t,o) + " days left" : "")), node("code", id));
      box.append(line);
    }
  }
  $("inspect").showModal();
}
function list() {
  const term = $("search").value.trim().toLowerCase();
  const view = orders.filter(o => o.id.includes(term) && (active === "All" ||
    (active === "Changes" ? ["Defer","Add"].includes(state.label(o)) : state.label(o) === active)));
  view.sort((a,b) => actions.indexOf(state.label(a)) - actions.indexOf(state.label(b)));
  $("tablebody").replaceChildren();
  for (const o of view) {
    const tr = $("tablebody").insertRow(), action = state.label(o);
    tr.insertCell().append(node("span", action, "badge " + action));
    const btn = node("button", short(o.id) + " ↗", "trace");
    btn.onclick = () => details(o);
    btn.setAttribute("aria-label", "Review lots for order " + o.id);
    tr.insertCell().append(btn);
    for (const text of ["Dec "+o.day, o.baskets, o.needs.PART001 || 0, money(o.cents)]) tr.insertCell().textContent = text;
  }
  $("empty").hidden = !!view.length;
  $("showing").textContent = view.length + " of " + orders.length;
  $("scroll").scrollTop = 0;
  for (const b of $("filters").children) b.setAttribute("aria-pressed", String(b.dataset.action === active));
}
// A second decision: how many bookings must actually move to reach the
// proposed count? This exact solver only applies to a single scarce part.
function leastDisruption(plan, incoming) {
  const goal = plan.proposal.length;
  if (plan.base.length + incoming >= goal) return null;
  const demand = need(orders);
  if (Object.keys(plan.stock).some(p => p !== "PART001" && demand[p] > plan.stock[p])) return null;
  // Freeze every protected decision. Orders without candy use no scarce
  // resource, so keeping all of them cannot worsen the primary objective.
  const fixed = plan.base.filter(o => o.day <= plan.day || !o.needs.PART001);
  const budget = plan.stock.PART001 + incoming - need(fixed).PART001;
  const count = goal - fixed.length;
  if (budget < 0 || count < 0 || count > budget) return null;
  // For each (orders, packs spent), keep the most original bookings.
  // Break ties by baskets, then cents. Descending counts prevent reuse.
  const best = Array.from({length:count + 1}, () => Array(budget + 1));
  best[0][0] = {kept:0, baskets:0, cents:0, rows:[]};
  function better(a, b) {
    if (!b) return true;
    if (a.kept !== b.kept) return a.kept > b.kept;
    if (a.baskets !== b.baskets) return a.baskets > b.baskets;
    return a.cents > b.cents;
  }
  for (const o of orders) {
    const packs = o.needs.PART001;
    if (o.day <= plan.day || !packs) continue;
    const booked = Number(plan.base.includes(o));
    for (let k = count; k > 0; --k) {
      for (let n = packs; n <= budget; ++n) {
        const prev = best[k-1][n-packs];
        if (!prev) continue;
        const next = {kept:prev.kept + booked, baskets:prev.baskets + o.baskets,
          cents:prev.cents + o.cents, rows:[...prev.rows, o]};
        if (better(next, best[k][n])) best[k][n] = next;
      }
    }
  }
  let winner;
  for (const option of best[count]) if (option && better(option, winner)) winner = option;
  if (!winner) return null;
  const chosen = fixed.concat(winner.rows);
  return {chosen, defer:plan.base.filter(o => !chosen.includes(o)),
    add:winner.rows.filter(o => !plan.base.includes(o))};
}

const callCount = option => new Set(option.defer.map(o => o.customer)).size;
const callLabel = n => n === 1 ? "1 customer" : n+" customers";

// All unprotected orders without candy already fit. Each deferral must buy
// its own replacement (>= 1 pack) before it can increase the order count.
// Even taking all of a store's useful deferrals cannot beat this bound.
function callFloor(plan, incoming) {
  const relief = new Map();
  for (const o of plan.base) {
    if (o.day <= plan.day || !(o.needs.PART001 > 1)) continue;
    relief.set(o.customer, (relief.get(o.customer) || 0) + o.needs.PART001 - 1);
  }
  const free = plan.stock.PART001 + incoming - need(plan.base).PART001;
  let gap = plan.proposal.length - plan.base.length - free, stores = 0;
  for (const n of [...relief.values()].sort((a,b) => b-a)) {
    if (gap <= 0) break;
    gap -= n;
    stores++;
  }
  return gap > 0 ? null : stores;
}

// Offer an equal-pack swap only if it reaches the customer lower bound.
// Keep every new order. The single-scarce-part check in leastDisruption
// guarantees that the rest of the bill of materials still fits.
function callSwap(plan, option, floor) {
  if (floor === null || callCount(option) <= floor) return null;
  let best;
  for (const keep of option.defer) {
    for (const delay of plan.base) {
      if (delay.day <= plan.day || !option.chosen.includes(delay) ||
          delay.needs.PART001 !== keep.needs.PART001) continue;
      const defer = option.defer.map(o => o === keep ? delay : o);
      if (callCount({defer}) !== floor) continue;
      const baskets = keep.baskets - delay.baskets, cents = keep.cents - delay.cents;
      if (best && (best.baskets > baskets || (best.baskets === baskets && best.cents >= cents))) continue;
      best = {defer, add:option.add, chosen:option.chosen.map(o => o === delay ? keep : o),
              keep, delay, baskets, cents};
    }
  }
  return best;
}

function showAlternative(plan, n) {
  const standard = leastDisruption(plan, n);
  const panel = $("minimum"), toggle = $("combine-calls");
  panel.hidden = !standard;
  toggle.onclick = null;
  toggle.setAttribute("aria-pressed", "false");
  $("swap").hidden = true;
  if (!standard) {
    panel.open = false;
    return;
  }
  const floor = callFloor(plan, n);
  const grouped = callSwap(plan, standard, floor);
  if (grouped) {
    $("swap").hidden = false;
    toggle.textContent = "Group calls by store";
    $("swap-note").textContent = callLabel(callCount(standard))+" → "+callLabel(floor)+
      ". Keep "+short(grouped.keep.id)+" for "+data.customers[grouped.keep.customer]+
      " and defer "+short(grouped.delay.id)+" for "+data.customers[grouped.delay.customer]+
      ". Coverage changes by "+(grouped.baskets > 0 ? "+" : "")+grouped.baskets+
      " baskets and "+(grouped.cents > 0 ? "+" : "")+money(grouped.cents)+" in order value.";
    toggle.onclick = () => {
      const enabled = toggle.getAttribute("aria-pressed") !== "true";
      toggle.setAttribute("aria-pressed", String(enabled));
      showMix(plan, enabled ? grouped : standard, floor);
    };
  }
  showMix(plan, standard, floor);
}

function showMix(plan, option, floor) {
  const contacts = callCount(option);
  $("call-count").textContent = callLabel(contacts)+" to contact"+
    (contacts === floor ? " · Fewest possible at this order count" : "");
  const [total, baskets, cents] = stats(option.chosen);
  const lost = option.defer.length;
  $("target").textContent = "Reach "+total+" orders with "+lost+(lost === 1 ? " deferral" : " deferrals");
  $("mix").textContent = baskets+" baskets · "+money(cents)+" · "+need(option.chosen).PART001+" packs used";
  $("keep-count").textContent = "Keep "+(plan.base.length - lost)+" of "+plan.base.length+
    " original bookings and add "+option.add.length+" orders.";
  for (const key of ["defer","add"]) {
    const list = $("alternate-"+key);
    list.replaceChildren();
    for (const o of option[key]) {
      const row = node("li", "");
      row.append(node("code", short(o.id)), " · Dec "+o.day+" · "+o.needs.PART001+
        (o.needs.PART001 === 1 ? " pack" : " packs"));
      if (key === "defer") row.append(node("span", data.customers[o.customer], "store"));
      list.append(row);
    }
  }
}

// The receipt forecast never alters the two on-hand plans or creates a lot.
function previewArrival(plan) {
  const curve = receiptCurve(orders,lots,plan);
  const input = $("packs"), example = $("compare-calls");
  example.hidden = true;
  example.onclick = null;
  $("arrival").hidden = !curve;
  for (const id of ["added-list","minimum","earliest"]) $(id).open = false;
  input.oninput = $("ceiling").onclick = $("receipt-download").onclick = null;
  if (!curve) return;
  const extra = orders.filter(o => plan.label(o) === "Add");
  const match = plan.proposal.length - plan.base.length;
  const single = extra.length && extra.length === plan.gap &&
    extra.every(o => o.needs.PART001 === 1);
  if (single && match > 2) {
    const test = leastDisruption(plan, 2);
    if (test && callSwap(plan, test, callFloor(plan, 2))) {
      example.hidden = false;
      example.onclick = () => {
        input.value = 2;
        input.oninput();
        $("minimum").open = true;
        $("combine-calls").focus({preventScroll:true});
        $("minimum").scrollIntoView({block:"start"});
      };
    }
  }
  const limit = curve.at(curve.maximum);
  const reachable = plan.base.length + limit.added.length;
  const minimum = curve.minimum;
  input.max = curve.maximum;
  input.value = match;
  $("ceiling").onclick = () => {
    input.value = minimum;
    input.oninput();
  };
  $("ceiling").textContent = "Reach "+reachable+" orders with "+minimum+" packs";
  $("full-mix").hidden = limit.used === minimum;
  $("full-mix").textContent = "Fill "+stats(plan.base.concat(limit.added))[1]+" baskets with "+limit.used+" packs";
  $("full-mix").onclick = () => {
    input.value = limit.used;
    input.oninput();
  };
  const ids = rows => rows.map(o => short(o.id)).join(" · ") || "No additions at this quantity.";
  input.oninput = () => {
    const n = input.valueAsNumber;
    showAlternative(plan, n);
    const {added,used} = curve.at(n);
    const [total,baskets,cents] = stats(plan.base.concat(added));
    $("quantity").textContent = n+" / "+curve.maximum;
    $("projected").textContent = total+" orders · "+baskets+" baskets · "+money(cents);
    $("change").textContent = "Keep all "+plan.base.length+" original bookings. Add "+added.length+
      " orders."+(curve.waiting ? " Locked waits through Dec "+plan.day+": "+curve.waiting+"." : "");
    $("receipt-use").textContent = used+" of "+n+" extra packs needed."+
      (added.length ? " First new pick on Dec "+dispatchDay(added[0])+"." : "");
    $("constraint").hidden = !curve.part || total < reachable;
    if (!$("constraint").hidden) {
      $("constraint").textContent = "Candy alone stops at "+reachable+" orders. To fill all "+
        (orders.length-curve.waiting)+" eligible orders, source "+curve.maximum+" extra candy packs and "+
        curve.deficit+" more packs of "+parts[curve.part]+" for shipments from Dec "+curve.cutoff+".";
    }
    $("shortage-hint").hidden = !single || n < match;
    $("included").textContent = ids(added);
    $("earliest").hidden = !single || n === 0 || n > extra.length;
    if (!$("earliest").hidden) {
      const before = extra.slice(0,n);
      const [,qty,value] = stats(plan.base.concat(before));
      $("earliest-summary").textContent = "Earlier one-pack orders first · "+qty+" baskets · "+money(value);
      $("earliest-ids").textContent = ids(before);
      const moved = before.filter(o => !added.includes(o));
      $("earliest-trade").textContent = moved.length ? "The optimized mix leaves "+moved.length+
        " of these waiting orders out, including "+short(moved[0].id)+" due Dec "+moved[0].day+
        ". Check urgency before approving." : "Both choices add the same orders.";
    }
    $("receipt-download").disabled = !added.length;
    $("receipt-download").onclick = () => saveCSV("forecast-plus-"+n, [
      ["forecast_only","incoming_budget","order","ship_date","candy_packs","baskets","value_cents"],
      ...added.map(o => ["ADD",n,o.id,scheduledDate(o),o.needs.PART001 || 0,o.baskets,o.cents])
    ]);
  };
  input.oninput();
}

// These are two independent, executable plans with zero receipts. Group
// deferrals by the sales order's customer ID, never by a name or an order.
function handoff(plan) {
  const panel = $("handoff"), select = $("strategy");
  const option = leastDisruption(plan, 0);
  panel.hidden = !option;
  panel.open = false;
  select.onchange = $("callbacks").onclick = $("route-picks").onclick = null;
  $("accounts").replaceChildren();
  if (!option) return;
  function route(queue) {
    const groups = new Map();
    for (const o of plan.base) {
      if (queue.includes(o)) continue;
      if (!groups.has(o.customer)) groups.set(o.customer, []);
      groups.get(o.customer).push(o);
    }
    const [,baskets,cents] = stats(queue);
    return {groups, baskets, cents, deferred:sum([...groups.values()], a => a.length),
      moves:picks(queue, plan.held, true)};
  }
  // The solver emits protected orders first. Restore chronological order
  // before consuming dated lots, including ties within each day.
  const proposal = route(plan.proposal);
  const fewest = route(orders.filter(o => option.chosen.includes(o)));
  const describe = r => r.groups.size + (r.groups.size === 1 ? " customer" : " customers") +
    " · " + r.deferred + (r.deferred === 1 ? " deferral" : " deferrals");
  $("handoff-title").textContent = "Who needs a call?  OpenEvolve · " + describe(proposal) +
    (fewest.groups.size < proposal.groups.size ? " · Compare with " + fewest.groups.size + " customers" : "");
  select.value = "proposal";
  select.onchange = () => {
    const key = select.value;
    const r = key === "proposal" ? proposal : fewest;
    $("impact").textContent = describe(r);
    $("route-cost").textContent = plan.proposal.length + " orders · " + r.baskets +
      " baskets · " + money(r.cents) + " covered";
    const cards = [], calls = [["customer_id","customer","order","committed_ship_date","baskets","order_usd"]];
    for (const [id, bookings] of r.groups) {
      const card = node("article", "");
      card.append(node("h3",data.customers[id]), node("code",id));
      for (const o of bookings) {
        const line = node("div","");
        line.append(node("code",short(o.id)),node("span","Dec "+o.day),node("span",money(o.cents)));
        card.append(line);
        calls.push([id,data.customers[id],o.id,"2026-12-"+String(o.day).padStart(2,"0"),o.baskets,(o.cents/100).toFixed(2)]);
      }
      cards.push(card);
    }
    $("accounts").replaceChildren(...cards);
    $("callbacks").onclick = () => saveCSV(key+"-customers",calls);
    const button = $("route-picks");
    button.disabled = !r.moves;
    button.textContent = r.moves ? "Ship-date picks ↓ CSV" : "Insufficient shelf life";
    button.onclick = r.moves ? () => download(key,r.moves,true) : null;
  };
  select.onchange();
}

function render() {
  state = plan(+$("day").value, $("lot").value);
  for (const key of ["base", "proposal"]) {
    state[key+"Today"] = picks(state[key], state.held);
    state[key+"Due"] = picks(state[key], state.held, true);
  }
  pickTiming();
  const a = stats(state.base), b = stats(state.proposal);
  $("results").replaceChildren();
  for (const [i,title] of ["Complete orders","Gift baskets","Order value"].entries()) {
    const item = node("div", "", "metric");
    const fmt = i === 2 ? money : String;
    item.append(node("small", title), node("strong",fmt(b[i])),node("em","+"+fmt(b[i]-a[i])+" vs. "+fmt(a[i])));
    $("results").append(item);
  }
  const lost = count("Defer"), added = count("Add");
  $("trade").textContent = lost ? added+" orders gain stock. "+lost+" lose it." : "Keep the original bookings.";
  $("protected").textContent = state.fixed.length + " of " + state.early.length +
    " orders due through Dec " + state.day + " fit in both plans. " +
    (lost ? "Contact the affected stores before switching." : "No safe improvement with the current policy.");
  $("stock").textContent = state.stock.PART001+" eligible packs";
  handoff(state);
  previewArrival(state);
  $("gap").textContent = state.gap ? "Find "+state.gap+" more packs" : "No extra packs for a swap";
  $("reason").textContent = state.gap ?
    "To cover both sets of bookings, confirm delivery of extra candy canes. Call "+calls[0].supplier+" first." :
    "Both plans cover the same orders. Check overdue shipments before promising any waiting orders.";
  $("bar").replaceChildren();
  $("filters").replaceChildren();
  active = added || lost ? "Changes" : "All";
  $("search").value = "";
  for (const action of ["Changes", ...actions, "All"]) {
    const n = action === "Changes" ? added+lost : action === "All" ? orders.length : count(action);
    const btn = node("button", action+" "+n, "filter "+action);
    btn.dataset.action = action;
    btn.onclick = () => {active = action; list()};
    $("filters").append(btn);
    if (actions.includes(action) && n) {
      const band = node("span", "",action);
      band.style.flex = n;
      band.title = action+" "+n;
      $("bar").append(band);
    }
  }
  list();
}
function download(key, rows = state[key+"Picks"], scheduled = state.scheduled) {
  const heading = ["order","part","lot","quantity","expires"];
  if (scheduled) heading.push("pick_date","days_left");
  const lines = rows.map(row => {
    const o = orderById.get(row[0]);
    return scheduled ? [...row, scheduledDate(o), shelfDays(row[4], o)] : row;
  });
  saveCSV(key+(scheduled ? "-by-ship-date" : ""),[heading, ...lines]);
}
function saveCSV(key, rows, filename) {
  const cell = value => /[",\r\n]/.test(value) ? '"'+String(value).replaceAll('"','""')+'"' : String(value);
  const raw = rows.map(row => row.map(cell).join(",")).join("\r\n")+"\r\n";
  const url = URL.createObjectURL(new Blob([raw], {type:"text/csv;charset=utf-8"}));
  const a = document.createElement("a");
  a.download = filename || "review-"+key+"-dec"+state.day+"-"+(short(state.held)||"all")+".csv";
  a.href = url;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 3000);
}
for (const [date, id, n] of lots.PART001) $("lot").add(new Option(short(id)+" · "+n+" packs",id));
for (const item of calls) {
  const block = node("div","","shipment");
  block.append(node("b", item.supplier), node("span", item.missing+" packs outstanding · Due Dec "+item.due.slice(-2)),
    node("div",item.carrier+" · ETA Dec "+Number(item.eta.slice(-2))), node("code","PO "+item.po),node("code","Shipment "+item.shipments));
  $("trace").append(block);
}
$("day").onchange = $("lot").onchange = render;
$("search").oninput = list;
$("schedule").onchange = pickTiming;
$("reset").onclick = () => { $("schedule").value = "today"; $("day").value = "14"; $("lot").value = ""; render() };
$("before").onclick = () => download("base");
$("after").onclick = () => download("proposal");
$("close").onclick = () => $("inspect").close();
render();
