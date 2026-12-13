// Optional drill-downs use the same checked snapshot as the native warehouse.
(() => {
  const {suppliers, followup, inventory, names, weather, replay} = data.checks;
  const rate = (num,den) => (100*num/den).toFixed(1)+"%";
  const vendors = [...suppliers].sort((a,b) => a.percent - b.percent);
  const total = key => sum(vendors, v => v[key]);
  $("otif").textContent = rate(total("onTimeInFull"), total("due"))+" on time in full";
  for (const [i, v] of vendors.entries())
    $("vendor").add(new Option(v.name+" · "+rate(v.onTimeInFull, v.due),i));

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
        box.append(node("b","Due "+item.due),node("code","PO "+item.po));
        tasks.set(item.po, box);
      }
      tasks.get(item.po).append(node("div",item.product+" · "+item.missing+" missing"));
    }
    $("pending").textContent = tasks.size+" orders to chase · "+missing.length+" lines";
    $("call-list").replaceChildren(...tasks.values());
  }

  const cutoff = date => new Date(Date.parse(date+"T00:00:00Z")+21*86400000).toISOString().slice(0,10);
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
    const n = groups.filter(group => group.some(row => reason(row,"2026-12-11") === "Eligible")).length;
    $("eligible").textContent = n+" of "+groups.length+" items pickable";
  }
  function lotCheck() {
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
      line.append(node("b",row === pick ? "First eligible" : reason(row,day)),
        node("div",expiry.slice(0,10)+" · "+q+" units"),node("code",id));
      return line;
    }));
  }

  $("reading").textContent = weather.humidity+"% RH · Dec "+Number(weather.stamp.slice(8,10));
  $("observed").textContent = "Open-Meteo recorded "+weather.humidity+"% relative humidity outdoors at the warehouse on "+
    weather.stamp.slice(0,10)+" at "+weather.stamp.slice(11,16)+" UTC. This is a saved observation.";
  function showStep(i) {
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
  $("product-id").onchange = $("ship-date").onchange = lotCheck;
  $("vendor").onchange = receiving;
  $("lot").addEventListener("change",available);
  $("reset").addEventListener("click",resetChecks);
  resetChecks();
  const titles = {suppliers:"Supplier follow-up",bins:"Earliest usable lot",weather:"Humidity alerts"};
  for (const [key,title] of Object.entries(titles)) {
    $(key+"-open").onclick = () => {
      $("check-title").textContent = title;
      for (const name of Object.keys(titles)) $(name+"-view").hidden = name !== key;
      if (key === "bins") lotCheck();
      if (key === "suppliers") receiving();
      $("warehouse").showModal();
      $("warehouse").scrollTop = 0;
    };
  }
  $("dismiss").onclick = () => $("warehouse").close();
})();
