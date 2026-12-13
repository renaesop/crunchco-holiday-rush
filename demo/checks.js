// Optional drill-downs use the same checked snapshot as the native warehouse.
(() => {
  const {suppliers, followup, inventory, names, weather, replay, carriers} = data.checks;
  const rate = (num,den) => (100*num/den).toFixed(1)+"%";
  const vendors = [...suppliers].sort((a,b) => a.percent - b.percent);
  const total = key => sum(vendors, v => v[key]);
  $("otif").textContent = rate(total("onTimeInFull"), total("due"))+" on time in full";
  for (const [i, v] of vendors.entries())
    $("vendor").add(new Option(v.name+" · "+rate(v.onTimeInFull, v.due),i));

  // The due date governs OTIF. Only the shipment ETA governs a carrier trace.
  function followUp(row) {
    if (row.shipments === "No open shipment")
      return {key:"supplier", name:row.supplier, task:"Request a dispatch reference"};
    if (row.eta < row.as_of)
      return {key:row.carrier, name:carriers[row.carrier], task:"Request proof of delivery or a revised ETA"};
    return {key:"monitor", name:"Receiving desk", task:"Check for receipt on the ETA date"};
  }

  function callSheets() {
    const routes = new Map();
    for (const row of followup) {
      const route = followUp(row);
      const contact = route.key === "supplier" ? row.supplier : route.key;
      if (!routes.has(contact)) routes.set(contact,{...route, records:new Map()});
      const orders = routes.get(contact).records;
      if (!orders.has(row.po)) orders.set(row.po,{...row, parts:[], units:0});
      const record = orders.get(row.po);
      record.parts.push(row.product+" × "+row.missing);
      record.units += Number(row.missing);
    }
    const groups = [...routes.values()];
    const watch = groups.find(g => g.key === "monitor");
    const calls = groups.filter(g => g !== watch).sort((a,b) => b.records.size - a.records.size);
    const orders = sum(calls,g => g.records.size);
    $("route-count").textContent = orders+" orders need a call · "+calls.length+" contacts";
    $("monitor-note").textContent = watch ?
      "The receiving desk tracks "+watch.records.size+" more orders. Their ETAs have not passed. Stock stays unchanged until receipt." : "";
    for (const {key,name,task,records} of watch ? [...calls,watch] : calls) {
      const list = [...records.values()].sort((a,b) =>
        a.eta.localeCompare(b.eta) || a.due.localeCompare(b.due) || a.po.localeCompare(b.po));
      const btn = node("button","");
      const qty = list.length+" order"+(list.length === 1 ? "" : "s");
      const label = node("div",name+" · "+qty);
      label.append(node("span",task));
      btn.append(label,node("strong","CSV ↓"));
      btn.setAttribute("aria-label","Download "+name+" · "+qty+" as CSV");
      btn.onclick = () => saveCSV(key,[
        ["as_of","contact","action","po","supplier","due","carrier","shipment","eta","packs_short","items"],
        ...list.map(r => [r.as_of,name,task,r.po,r.supplier,r.due,carriers[r.carrier] || "",
          key === "supplier" ? "" : r.shipments,key === "supplier" ? "" : r.eta,r.units,r.parts.join(" / ")])
      ],"receiving-"+key+"-"+list[0].as_of+".csv");
      $("call-routes").append(btn);
    }
  }
  callSheets();

  function receiving() {
    const v = vendors[$("vendor").value];
    const dist = node("div","");
    dist.id = "dist";
    dist.setAttribute("aria-hidden","true");
    for (const n of [v.onTimeInFull, v.lateCompleted, v.openShort]) {
      const piece = node("span","");
      piece.style.flex = String(n);
      dist.append(piece);
    }
    $("performance").replaceChildren(dist,
      node("p",v.onTimeInFull+" of "+v.due+" on time in full · "+v.lateCompleted+" late arrivals · "+v.openShort+" still short","hint"));
    const missing = followup.filter(r => r.supplier === v.name)
      .sort((a,b) => a.due.localeCompare(b.due) || a.po.localeCompare(b.po));
    const tasks = new Map();
    for (const item of missing) {
      if (!tasks.has(item.po)) {
        const box = node("div","","ticket");
        const route = followUp(item);
        const detail = route.key === "supplier" ? "No open shipment" :
          carriers[item.carrier]+" · ETA "+item.eta+" · "+short(item.shipments);
        box.append(node("b","Due "+item.due),node("code","PO "+item.po),
          node("span",detail,"next-step"),node("span",route.task,"hint"));
        tasks.set(item.po, box);
      }
      tasks.get(item.po).append(node("div",item.product+" · "+item.missing+" missing"));
    }
    $("pending").textContent = tasks.size+" orders to chase · "+missing.length+" lines";
    $("call-list").replaceChildren(...tasks.values());
  }

  const snapshot = "2026-12-11", monday = "2026-12-14";
  const shift = (day, days) => new Date(Date.parse(day+"T00:00:00Z")+days*86400000).toISOString().slice(0,10);
  const cutoff = day => shift(day,21);
  const dec = day => "Dec "+Number(day.slice(-2));
  const fmt = n => n.toLocaleString("en-US");
  for (let n = 10; n <= 24; n++)
    $("ship-date").add(new Option("Dec "+n+", 2026","2026-12-"+n));
  const reason = ([expires,id,q],day) => {
    if (q <= 0) return "Out of stock";
    if (id === state.held) return "On hold";
    if (expires.slice(0,10) < day) return "Expired";
    if (expires.slice(0,10) <= cutoff(day)) return "Shelf life too short";
    return "Eligible";
  };
  for (const [p,name] of Object.entries(names)) $("product-id").add(new Option(p+" · "+name,p));
  function available() {
    const groups = Object.values(inventory);
    const n = groups.filter(group => group.some(row => reason(row,snapshot) === "Eligible")).length;
    $("eligible").textContent = n+" of "+groups.length+" items pickable";
  }
  // Keep the same held lot on both sides. Only shelf life changes.
  const batches = Object.entries(inventory).flatMap(([part,group]) =>
    group.map(row => ({part, row, last:shift(row[0].slice(0,10),-22)})));
  function windowCheck() {
    const day = $("ship-date").value;
    const usable = d => batches.filter(b => reason(b.row,d) === "Eligible");
    const countPacks = list => sum(list,b => b.row[2]);
    const base = usable(snapshot), total = countPacks(usable(day));
    const jump = day === monday ? snapshot : monday;
    $("stock-jump").textContent = jump === monday ? "Check Monday, Dec 14" : "Back to Dec 11";
    $("stock-jump").onclick = () => {
      $("ship-date").value = jump;
      windowCheck();
      lotCheck();
    };
    $("stock-count").textContent = fmt(total)+" packs clear on "+dec(day);
    const lost = base.filter(b => reason(b.row,day) !== "Eligible")
      .sort((a,b) => a.last.localeCompare(b.last) || a.row[1].localeCompare(b.row[1]));
    const hold = state.held ? " Held lot "+short(state.held)+" excluded throughout." : "";
    $("stock-change").textContent = (day === snapshot ?
      fmt(total-countPacks(usable(monday)))+" packs will miss Monday’s cutoff." :
      fmt(Math.abs(total-countPacks(base)))+(day < snapshot ? " more" : " fewer")+" than on Dec 11.")+hold;
    const details = $("cutoff-details");
    details.hidden = !lost.length;
    details.open = lost.length > 0 && lost.length <= 3;
    $("cutoff-label").textContent = lost.length+" "+(lost.length === 1 ? "lot misses" : "lots miss")+" the cutoff";
    $("cutoff-queue").replaceChildren(...lost.map(({part,row,last}) => {
      const button = node("button","");
      const text = node("div",part+" · "+names[part]);
      text.append(node("span","Last ship date "+dec(last)+" · "+short(row[1])));
      button.append(text,node("strong",fmt(row[2])+" packs"));
      button.onclick = () => {
        $("product-id").value = part;
        details.open = false;
        lotCheck(row[1]);
        $("product-id").focus({preventScroll:true});
        $("pickers").scrollIntoView({block:"start"});
      };
      return button;
    }));
    $("cutoff-download").onclick = () => {
      const rows = lost.map(({part,row,last}) => [snapshot,day,part,names[part],row[1],row[2],row[0].slice(0,10),last]);
      saveCSV("cutoff", [["snapshot","ship_date","item","product","lot","packs","expiry","last_ship_date"],...rows],
              "shelf-life-"+day+"-"+(short(state.held)||"all")+".csv");
    };
  }
  function lotCheck(highlight) {
    const day = $("ship-date").value, through = cutoff(day);
    const bins = inventory[$("product-id").value];
    const pick = bins.find(row => reason(row,day) === "Eligible");
    const result = node("div","","chosen");
    if (pick) {
      const [expiry,id,q] = pick;
      result.append(node("b","First eligible · "+q+" units available · Expires "+expiry.slice(0,10)),node("code",id));
    } else result.append(node("b",bins.length ? "No eligible lot" : "No lots recorded for this product"));
    $("lot-result").replaceChildren(node("p","Exclude expiries through "+through+" (21 days), empty lots and any held lot.","hint"),result);
    $("lot-reasons").replaceChildren(...bins.map(row => {
      const [expiry,id,q] = row;
      const line = node("div","","ticket");
      if (id === highlight) line.classList.add("deadline");
      line.append(node("b",row === pick ? "First eligible" : reason(row,day)),
        node("div",expiry.slice(0,10)+" · "+q+" units"),node("code",id));
      return line;
    }));
  }

  $("reading").textContent = weather.humidity+"% RH · Dec "+Number(weather.stamp.slice(8,10));
  $("observed").textContent = "Open-Meteo recorded "+weather.humidity+"% relative humidity outdoors at the warehouse on "+
    weather.stamp.slice(0,10)+" at "+weather.stamp.slice(11,16)+" UTC. This is a saved observation.";
  // Replay one independent hold against the same ship-date commitments each time.
  function holdCookie({part, lot, expiry, units, orders}) {
    const stock = lots[part].filter(x => x[1] !== lot && x[1] !== state.held).map(x => [...x]);
    const csv = [["priority_through","existing_hold","test_hold","part","order","ship_date",
      "required","scheduled_lots","remaining_lots","allocated","uncovered"]];
    let missing = 0, first = null;
    for (const o of state.proposal) {
      const n = o.needs[part];
      if (!n) continue;
      const before = state.proposalDue.filter(([id,p]) => id === o.id && p === part)
        .map(([,,uid,q]) => uid+" x "+q);
      const after = [];
      const left = draw(stock, o, n, true, (uid,q) => after.push(uid+" x "+q));
      missing += left;
      if (left && !first) first = o;
      csv.push(["2026-12-"+state.day,state.held,lot,part,o.id,scheduledDate(o),n,
        before.join(" | "),after.join(" | "),n-left,left]);
    }
    return {part, lot, expiry, units, orders, csv, missing, first};
  }
  function inspectCookies(open) {
    const list = $("cookie-list");
    list.replaceChildren();
    $("cookie-check").hidden = !open;
    if (!open) return;
    const summary = $("cookie-summary"), scope = $("cookie-scope");
    if (!state.proposalDue) {
      summary.textContent = "No complete ship-date plan available.";
      scope.textContent = "";
      return;
    }
    const groups = new Map(), touched = new Set();
    for (const [id,part,lot,n,expiry] of state.proposalDue) {
      if (!data.checks.cookies.includes(part) || dispatchDay(orderById.get(id)) > state.day) continue;
      if (!groups.has(lot)) groups.set(lot,{part,lot,expiry,units:0,orders:new Set()});
      const item = groups.get(lot);
      item.units += n;
      item.orders.add(id);
      touched.add(id);
    }
    const cases = [...groups.values()].map(holdCookie).sort((a,b) => b.missing - a.missing ||
      (a.first && b.first && dispatchDay(a.first)-dispatchDay(b.first)) ||
      a.expiry.localeCompare(b.expiry) || a.lot.localeCompare(b.lot));
    summary.textContent = "Through Dec "+state.day+" · "+touched.size+" orders · "+
      sum(cases, c => c.units)+" packs · "+cases.length+" lots";
    scope.textContent = "Each row holds one lot from Dec 11 and rechecks all "+state.proposal.length+
      " OpenEvolve orders through Dec 24 by ship date. Keep at least 22 days of shelf life. "+
      (state.held ? "Lot "+short(state.held)+" stays on hold. " : "")+"Do not add the gaps together.";
    for (const c of cases) {
      const row = node("div","",c.first ? "ticket risk" : "ticket");
      const details = node("div");
      details.append(node("b",parts[c.part]+" · "+short(c.lot)),
        node("div",c.units+" packs for "+c.orders.size+(c.orders.size === 1 ? " order" : " orders")+" through Dec "+state.day,"hint"));
      details.append(c.first ?
        node("strong",c.missing+(c.missing === 1 ? " pack" : " packs")+" short · first gap Dec "+dispatchDay(c.first)+" · "+short(c.first.id)) :
        node("div","Other lots cover every order."));
      const button = node("button","Order CSV ↓");
      button.setAttribute("aria-label","Download order impact for lot "+short(c.lot));
      button.onclick = () => saveCSV("inspect-"+short(c.lot),c.csv);
      row.append(details,button);
      list.append(row);
    }
  }
  let currentStep;
  function showStep(i) {
    currentStep = i;
    const row = replay[i];
    let open = false;
    for (const record of replay.slice(0,i+1)) {
      if (record.action !== "unchanged") open = record.action === "opened";
    }
    for (const [j,btn] of [...$("steps").children].entries()) btn.setAttribute("aria-pressed", String(i === j));
    const label = row.action === "unchanged" ? (open ? "Issue stays open" : "No open issue") :
      (open ? "Issue opened" : "Issue closed");
    const result = node("div","","chosen");
    result.append(node("b","Step "+(i+1)+" · "+row.humidity+"% · "+label),
      node("span",row.duplicateSuppressed ? "Repeating this observation caused no second action." : ""));
    $("issue-result").replaceChildren(result);
    inspectCookies(open);
  }
  for (const [i,row] of replay.entries()) {
    const btn = node("button",row.humidity+"%");
    btn.setAttribute("aria-label","Step "+(i+1)+", "+row.humidity+"%");
    btn.onclick = () => showStep(i);
    $("steps").append(btn);
  }
  function resetChecks() {
    $("vendor").selectedIndex = 0;
    $("product-id").value = "PART004";
    $("ship-date").value = "2026-12-11";
    available();
    showStep(1);
  }
  $("product-id").onchange = () => lotCheck();
  $("ship-date").onchange = () => { windowCheck(); lotCheck(); };
  $("vendor").onchange = receiving;
  $("lot").addEventListener("change",available);
  $("reset").addEventListener("click",resetChecks);
  resetChecks();
  const titles = {suppliers:"Supplier follow-up",bins:"Earliest usable lot",weather:"Humidity alerts"};
  for (const [key,title] of Object.entries(titles)) {
    $(key+"-open").onclick = () => {
      $("check-title").textContent = title;
      for (const name of Object.keys(titles)) $(name+"-view").hidden = name !== key;
      if (key === "bins") { windowCheck(); lotCheck(); }
      if (key === "suppliers") receiving();
      if (key === "weather") showStep(currentStep);
      $("warehouse").showModal();
      $("warehouse").scrollTop = 0;
    };
  }
  $("dismiss").onclick = () => $("warehouse").close();
})();
