# Holiday Rush for CrunchCo

**TL;DR** Warehouse staff can see which suppliers deliver complete orders on time, find the earliest safe shipping lot, and open a humidity incident before damp weather damages stock. The app runs in the SC namespace of InterSystems Supply Chain Orchestrator Community Edition. It installs an IRIS dashboard, two Business KPIs, an authenticated inventory API, and a weather integration service.

**Project brief** · [To fill seven more orders, how many customers need a call?](https://github.com/renaesop/crunchco-holiday-rush/blob/main/docs/brief.md) · [中文版](https://github.com/renaesop/crunchco-holiday-rush/blob/main/docs/brief.zh-CN.md)

[Start SCO locally](#run-on-a-local-contest-instance) · [Try the dispatch planner](https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/a9b18c1cf7355ccda316aea80e5f694b14ec1ed8/demo/index.html) · [Watch Sam review the Monday orders (51 seconds, MP4)](https://raw.githubusercontent.com/renaesop/crunchco-holiday-rush/main/verification/monday.mp4) · [Open the supplier call list](#who-should-sam-call-first) · [Reproduce the decisions](#can-we-cover-more-christmas-orders)

**Stock check for December 11** · Only **53,123 of 122,783 packs (43.27%)** clear the shipping cutoff. [See which packs can ship](#which-packs-can-ship) before promising a delivery.

**One lot on hold?** To cover 89 orders while keeping the 77 bookings still feasible by date, Sam needs **12 extra candy cane packs**. [Compare that request with a plan that moves two orders](#how-many-packs-should-sam-request).

## Try a stock decision in the browser

[Open the dispatch planner](https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/a9b18c1cf7355ccda316aea80e5f694b14ec1ed8/demo/index.html). If the hosting service shows a confirmation, choose **Open the page**. No account or installation is needed. For offline use, download [the same self-contained page](demo/index.html) and open it locally.

1. Start with **Dec 14** and **No hold**. With the available stock, the planner fills 89 complete orders against 82 in ship-date order. Select **Defer** and open order **d45bc476** to see which lots it would lose. It needs two candy cane packs.
2. Open **Who needs a call?** and select **Fewest deferrals**. Sam can still ship 89 orders while contacting four customers instead of six. Download the customer list and the matching ship-date picks. Both use only stock on hand.
3. Open **Trace two incoming shipments**. Both sets of orders fit with 14 more usable packs. The first call goes to Cocoa Ridge, whose 440 packs are overdue. A shipment in transit adds nothing to available stock.
4. In **What if a delivery arrives?**, try 0, 7 and 14 extra packs. You can keep all 82 original orders and cover 82, 89 or 96 orders respectively. Choose **Compare calls with 2 extra packs** to see when [two customers can cover all three delays](#could-sam-make-one-fewer-call). The table and pick lists use only stock on hand. Try **Reach 143 orders with 122 packs** to [find the next bottleneck](#when-should-sam-stop-buying-candy).
5. Set extra packs to **0** and expand **Reach 89 orders with 5 deferrals**. Move to **4**. Only order **76eb37dc** would have to wait. [See the calculation](#how-many-stores-need-a-call).
6. Hold lot **179458b8** to simulate a quality check. With 60 eligible packs, coverage drops to 79 orders versus 77 by date. Move the priority date to **Dec 15**. The app keeps the original 77 orders because both plans have identical order, basket and value totals. Reset to compare the two pick lists.

### Which cookie lot should Sam inspect first?

Open **Alert & lot checks** at the default 85% test step. Check the room and package seals first. The outdoor reading cannot establish damage. The 28 orders that need cookies through Monday use 148 packs from five lots. Two gingerbread lots have consequences after Monday.

| Hold one lot from Dec 11 | Packs due through Dec 14 | First uncovered order | Packs short through Dec 24 |
|---|---:|---|---:|
| `258f96f8` | 14 | Dec 23 · `9693747f` | 13 |
| `7c6c1fec` | 39 | Dec 24 · `acae8c74` | 2 |

Inspect `258f96f8` first. Despite its smaller Monday commitment, losing it leaves the earlier and larger gap. Other lots can cover any one of the remaining three holds. Each row starts from the same 89 orders, so the gaps cannot be added. Open **Order CSV** for the original lots, replacements and uncovered packs on each order that needs that product. The [independent check](tests/check_inspections.py) rebuilds stock each ship day and enforces the 22-day minimum.

### Who can trace the missing shipment?

Open **Supplier performance**. The supplier's due date tells Sam who is late. A shipment’s ETA tells him whether to chase the carrier. The five CSVs use the same Friday, Dec 11 snapshot across all suppliers.

* **Call three carriers.** The ETA has passed on 27 orders. Download FedEx (12), DHL (8) or UPS (7) to request proof of delivery or a revised ETA. In the FedEx sheet, find PO `2f68421d`. One shipment covers 870 missing packs across three lines, including the 440 candy cane packs Sam needs to trace.
* **Ask Harvest Hollow for a shipment reference.** PO `5dae007c` is missing 680 packs across three lines. No open shipment links to those lines.
* **Keep four orders with the receiving desk.** Their ETAs fall on or after Dec 11. Three already missed the supplier due date. Keep them in the shortage figures and check again on arrival.

Each purchase order appears on exactly one sheet. All 63 short lines are accounted for. The 17,220 outstanding units add nothing to available stock. The [browser checks](tests/check_warehouse.py) compare the downloads with the organizer's carrier and shipment records.

### Which lots will miss Monday’s cutoff?

Open **Check shelf life** with **No hold**, then choose **Check Monday, Dec 14**. At Friday's stock levels, **49,666 packs** clear Monday's cutoff, down **3,457** from Dec 11. All 16 stocked items still have at least one usable lot. An item count alone hides the change.

| Item | Lot prefix | Packs crossing cutoff | Last ship date | First eligible Monday lot |
| --- | --- | ---: | --- | --- |
| Peppermint bark | `1c9129bd` | 1,560 | Dec 11 | `a19888ce` · 880 packs |
| Roasted cinnamon almonds | `6742eed0` | 1,804 | Dec 12 | `b8f4f7f6` · 380 packs |
| Gingerbread cookies | `7c6c1fec` | 93 | Dec 13 | `258f96f8` · 50 packs |

Select a row to check the next usable lot and see why the original lot dropped out. **Download affected lots** gives the packing team full lot IDs, expiry dates and last ship dates. A replacement lot may cover only part of a booking. Verify quantities in **Order review** before committing to a store.

The comparison holds stock and any manual hold constant. A lot needs more than 21 calendar days remaining, so its last ship date is 22 days before expiry. No receipts, picks or write-offs are assumed. The ship date in this check leaves the main plan unchanged.

### Can the same orders wait until their ship dates?

Yes, if Sam changes the lots. With **Dec 14** and **No hold**, the Dec 11 list works for immediate dispatch. Reusing that list on the promised ship dates would leave 67 of the 89 OpenEvolve orders with at least one ingredient at or below the 21-day limit.

In **Order review**, change **When will you pick?** to **On each ship date**. Open **7e794f03**. On Dec 12 the Jan 2 lot of PART002 has exactly 21 days left. The planner selects the Jan 9 lot instead, with 28 days left. Both CSVs now include the pick date and remaining shelf life for every line.

| Plan | Orders needing a different lot | Complete orders after reassignment | Shortest remaining shelf life |
|---|---:|---:|---:|
| Date priority | 60 | 82 | 22 days |
| OpenEvolve | 67 | 89 | 22 days |

The planner keeps the order selection fixed, dispatches overdue orders on Dec 11 and consumes the earliest eligible lots in ship-date order. Each draw reduces the stock left for later dates. The plan still covers 182 baskets worth $9,058.18 without incoming stock. This assumes picking and shipping on the same day with no other withdrawals. The delivery slider remains a separate forecast. If either plan runs short, the browser disables the ship-date option. [Check the recorded results](verification/demo.json).

### Check the warehouse before promising stock

Open one of the three checks above the plan. Each opens in place and leaves the current comparison intact.

| Question | Action | What to check |
|---|---|---|
| Who owes us stock? | In **Supplier performance**, choose Cocoa Ridge Chocolatiers. | Of 209 orders due, 178 arrived on time in full, 23 arrived late and 8 are still short. Find the 440 missing packs on PO `2f68421d`. Each short PO appears once with its missing lines. |
| Can the same lot go out tomorrow? | In **Check shelf life**, keep PART004 and switch between Dec 10 and Dec 11. | The Jan 1 lot has 22 days left on Dec 10, then only 21. The first eligible lot changes from 70 units to 93 units expiring Jan 4. The comparison holds stock constant. |
| Will repeated readings flood the queue? | In **Alert & lot checks**, follow the six readings from left to right. | At 85% the issue opens. It stays open at 91% and 79%, closes at 75%, then reopens at 88%. These steps replay an [isolated SCO test](verification/alerts.json). The separate 75% reading on Dec 4 is a saved outdoor observation. |

The browser runs the [allocation logic](demo/planner.js) and [warehouse checks](demo/checks.js) locally. It combines the Dec 11 contest snapshot with the [verified SCO shortage lines](demo/shortages.csv) and [recorded KPI results](verification/native-http.json). Both plans recalculate from the remaining lots, order requirements and OpenEvolve weights. The hosted page never writes to SCO. Install the native app below for live inventory queries and weather ingestion.

To rebuild, point `RUSH_DATASET` at the [pinned case files](#verify-without-a-model). With Playwright for Python and Chromium installed, run the optional parity check. It compares all 24 combinations with [reserve.py](scripts/reserve.py), including individual lot draws. Pass `--url` followed by the public demo URL to check the hosted copy.

```sh
python3 demo/build.py "$RUSH_DATASET"
python3 tests/check_demo.py "$RUSH_DATASET"
python3 tests/check_receipts.py "$RUSH_DATASET"
python3 tests/check_warehouse.py "$RUSH_DATASET"
python3 tests/check_inspections.py "$RUSH_DATASET"
```

## Run on a local contest instance

You need Docker with Compose for Linux containers, Git, Bash and Python 3. Run the commands from this repository on Linux or macOS. Use a fresh instance to avoid combining inventories. The installation imports the CrunchCo records into a dedicated SCO Community Edition 2026.1-1.7.3 instance.

### Quick start

```sh
git clone https://github.com/renaesop/crunchco-holiday-rush.git
cd crunchco-holiday-rush
python3 scripts/quickstart.py
```

Leave port 52773 free. The [launcher](scripts/quickstart.py) starts the official image, waits for production startup, downloads the pinned contest dataset and installs the app. It checks the six supplier totals, the first safe PART001 lot, the weather reading and both stock pivots in SC. Expect **1,006 of 1,267 orders** on time in full and **10 packs** in that lot. See the [two clean installation results](verification/quickstart.json).

Open the [local portal](http://localhost:52773/csp/sys/%25CSP.Portal.Home.zen), select **SC**, then **Analytics → User Portal → Holiday Rush → Monday receiving**. Set the container ID for the remaining command-line examples.

```sh
export IRIS_CONTAINER=$(docker compose -p crunchco-review ps -q sco)
```

By default the weather service receives a recorded outdoor reading of **75%** from December 4, 2026 at 03:30 UTC. For a current reading, add `--live-weather` to the initial launch command. To use a local checkout of the organizer's data at revision `90f15b9`, add `--dataset /path/to/organizer/dataset`.

The launcher leaves any existing `crunchco-review` containers untouched, including stopped ones. To inspect startup, run `docker compose -p crunchco-review logs sco`. When finished, run `docker compose -p crunchco-review down --volumes` to discard the review instance and its data.

### Manual installation

Use this alternative when you want to run each step separately.

1. Start the official SCO image and bind its web portal to localhost. Wait until the container log shows `Interoperability System Startup Complete`. Press Ctrl-C to leave the log viewer. Docker keeps the container running in the background.

   ```sh
   docker compose up -d
   export IRIS_CONTAINER=$(docker compose ps -q sco)
   docker logs --follow "$IRIS_CONTAINER"
   ```

2. Run the installer. It downloads the organizer's pinned snapshot (`90f15b9`), imports the nine source tables and stages the sales and BOM CSVs for planning and installs the dashboard, KPIs, API and humidity service. The weather adapter uses Open-Meteo's current outdoor humidity for the coordinates of CrunchCo's Harrisburg warehouse. Its UTC observation time is independent of the December 11 inventory snapshot.

   ```sh
   bash scripts/install.sh
   ```

   For an offline installation on an existing SCO instance, use a local copy of the organizer's dataset at the same revision and the recorded weather observation.

   ```sh
   python3 -c 'import json; print(json.dumps(json.load(open("verification/native-http.json"))["weatherObservation"]))' > /tmp/holiday-weather.json
   export RUSH_WEATHER_JSON=/tmp/holiday-weather.json
   bash scripts/install.sh /path/to/organizer/dataset
   ```

3. Open the [local IRIS portal](http://localhost:52773/csp/sys/%25CSP.Portal.Home.zen). Select namespace **SC**, open Analytics, then select **Holiday Rush → Monday receiving** in the User Portal. For the inventory route, grant the intended SCO reader the installer-created role **RushWarehouseReader** alongside normal namespace read access. The Business KPI routes use the platform's existing analytics authorization.

## Which packs can ship?

In **SC → Analytics → User Portal → Holiday Rush → Monday receiving**, read **Shelf life at dispatch (packs)** alongside the supplier and humidity panels. The warehouse ships only lots with more than three weeks left. As of December 11, 2026, more than half the stock is still in date but too close to expiry to dispatch.

| Decision | Lots | Packs | Share of packs |
| --- | ---: | ---: | ---: |
| Expired before December 11 | 8 | 5,091 | 4.15% |
| Hold lots expiring December 11 through January 1 | 54 | 64,569 | 52.59% |
| Ship lots expiring January 2 or later | 57 | 53,123 | 43.27% |

Each share is rounded independently. The [IRIS cube](src/Rush/StockCube.cls) counts positive lots at LOC-WARE-001. One of the 120 inventory records has no stock. Clearing this cutoff still leaves the order planner to match items and quantities to customer orders.

Open **Holiday Rush → Packs by item** to check a specific product. Of 713 packs of gingerbread cookies (PART004), 320 have expired, 160 are on hold and 233 can ship. The hold includes 70 packs expiring on January 1, exactly 21 days away. All 1,560 packs in the PART002 lot expiring on January 2 clear the cutoff.

[Inspect the saved pivots](verification/receiving-bi.json) or [review the lot check](verification/stock.json). To repeat it, keep the review container running, set `IRIS_CONTAINER` as [shown above](#run-on-a-local-contest-instance) and use the [pinned organizer dataset](#verify-without-a-model).

```sh
python3 tests/check_stock.py /tmp/holiday-sco-case/dataset "$IRIS_CONTAINER"
```

The check compares every lot ID, item, quantity and shelf-life band to `productInventory.csv`, then verifies the two saved pivots. Expect `119` matched lots across `16` items and `53123 of 122783 packs clear the shelf-life check.`

## Who should Sam call first?

A late delivery may already be on the shelf. On December 11, calling the supplier with the worst delivery rate would reach just three of the 32 orders still short. Calling the two suppliers with eight shortages each covers half the backlog.

[![Streamlit showing the supplier queue from three live IRIS BI pivots](verification/receiving.png)](verification/receiving.png)

This implements [InterSystems Community Opportunity DPI-I-710](https://ideas.intersystems.com/ideas/DPI-I-710) for the Monday receiving dashboard. The [Streamlit client](bi/receiving.py) starts a local IRIS session through Docker. [Rush.ReceivingBI](src/Rush/ReceivingBI.cls) executes the four [Monday receiving](src/Rush/WarehouseDashboard.cls) pivots and **Packs by item** through `%DeepSee.Utils.%GetMDXFromPivot`. A separate MDX query crosses vendor and order outcome. [The client](bi/cube.py) checks both margins of the cross-tab against the original pivots before showing a ranking. Its weather panel uses the observation's own UTC timestamp.

After the install above, use a local Docker account with access to the contest container. Run these commands from the repository root with Python 3.12.

```sh
python3.12 -m venv /tmp/rush-bi-env
/tmp/rush-bi-env/bin/python -m pip install -r bi/requirements.txt
: "${IRIS_CONTAINER:?Set IRIS_CONTAINER using the installation instructions first}"
test -n "$IRIS_CONTAINER" && /tmp/rush-bi-env/bin/streamlit run bi/receiving.py --server.address 127.0.0.1 --browser.gatherUsageStats false
```

1. Open the local URL printed by Streamlit. Look for **Live IRIS BI · SC**. Choose **Refresh pivots** to rerun the saved analyses against the current cubes. A failed refresh removes the ranking.
2. In **Open shortages**, inspect Cocoa Ridge Chocolatiers. It has eight incomplete orders and 23 completed late. Harvest Hollow Nut Co. also has eight incomplete orders. Cocoa Ridge comes first because its delivery rate is lower.
3. Choose **Lowest on-time rate**. Prairie Crunch Snacks now comes first. Its 85 late but complete orders explain much of the gap. Ask about the cause of the delays separately from the three outstanding orders.

To review without Docker, install the same Python dependency and run `env -u IRIS_CONTAINER /tmp/rush-bi-env/bin/streamlit run bi/receiving.py --server.address 127.0.0.1 --browser.gatherUsageStats false`. This mode displays **Recorded IRIS BI run** and uses [a capture from the official SCO container](verification/receiving-bi.json). The recorded weather value comes from the offline installation example. Stop Streamlit with Ctrl-C. Run `python3 tests/test_receiving.py` to compare all six suppliers with [the independent calculation](verification/reference-20261211.json).

## Which shipment needs a call?

Sam needs **14 more usable packs of candy canes** to protect all the original reservations and accept the extra orders found by [OpenEvolve](#can-we-cover-more-christmas-orders). The two outstanding purchases look promising. Both have already missed their shipment ETA, even though one purchase order is still due today.

### Decide in Tableau

[Download the Tableau workbook](https://raw.githubusercontent.com/renaesop/crunchco-holiday-rush/main/bi/tableau/Receiving.twbx) and open it with Tableau Desktop 2026.1 or newer. It includes a local Hyper snapshot of the 63 incomplete purchase lines in the [SCO export](scripts/backlog.py). No warehouse credentials are needed.

1. On **Candy cane calls**, select **1. Past due** in Priority. Ask Cocoa Ridge to trace shipment `d9882c88` with CAR002. All 440 packs on this line are outstanding. Confirm at least 14 usable packs before adding orders.
2. Switch to **2. Due today**. Harvest Hollow has 210 packs outstanding on purchase order `01ac1c54`. Both shipments missed their Dec 8 arrival estimate. Keep them out of available stock until received.
3. On **Open orders**, compare suppliers by incomplete purchase orders. One flag per purchase order prevents double counting. Only supplier and priority can filter that chart because both are constant on each order. On **Shipment detail**, filter by component before comparing short quantities. Packs and cartons have different units.

[Build and check the workbook](bi/tableau/README.md) · [Hyper query results](verification/tableau.json). The workbook passed XML schema checks, Document API readback and Hyper data checks. Visual rendering in Tableau Desktop remains unverified.

### Optional Rill view

[![Rill Explore filtered to the missing component, showing both suppliers, PO references and expected dates](verification/backlog.png)](verification/backlog.png)

After the SCO install, use [Rill Developer](https://docs.rilldata.com/developers/get-started/quickstart) locally. Tested with v0.93.5. Run on a trusted workstation with access to the local Docker instance. The refresh reads the SC namespace and writes an ignored extract. It needs no Rill Cloud project.

```sh
: "${IRIS_CONTAINER:?Set IRIS_CONTAINER using the installation instructions first}"
python3 bi/refresh.py && rill start bi/rill --reset --preview --pull-env=false
```

1. Open **Which shipment needs a call?** in [Rill](http://localhost:9009/). The December 11 snapshot has 32 distinct open purchase orders across 63 incomplete lines. Filter by component before comparing quantities. A bag and a carton are different units.
2. Under **To keep all bookings**, select **PART001 · 14 needed**. The plan needs 14 in total. Rill shows 650 units outstanding on two POs. Only 440 units are past the requested date.
3. Click **Past due**. Ask Cocoa Ridge Chocolatiers and carrier CAR002 to trace PO `2f68421d`, shipment `d9882c88`. It was requested for December 10. The other 210 packs from Harvest Hollow Nut Co. are due December 11. Both shipment ETAs were December 8.
4. Check the actual receipt and expiry before changing reservations. Until then, leave the current bookings intact. **Clear filters** returns to all suppliers. Stop Rill with Ctrl-C and rerun the commands for a new extract.

The [Embedded Python export](scripts/backlog.py) reads six live SCO tables, recalculates the two reservation plans on native inventory, and checks the set of open POs against IRIS. Each shipment receipt reduces only its own line. The [refresh](bi/refresh.py) reconciles distinct orders per supplier with the BI pivots before replacing the local CSV. [Rill metrics](bi/rill/metrics/receiving.yaml) aggregate the gaps. The eight-character IDs are display hints. Use the full IDs in the dashboard to trace a shipment.

[Recorded checks](verification/backlog.json) cover two container runs and browser filtering. To compare every missing line to the original contest CSVs, run `python3 tests/check_backlog.py "$RUSH_DATASET" bi/rill/backlog.csv` with `RUSH_DATASET` pointing to the pinned organizer dataset directory.

## A Monday morning in receiving

Start with **Supplier delivery reliability** on the dashboard. Prairie Crunch Snacks supplied every line on time for 111 of 199 due orders, or 55.78%. Ribbon & Box Packaging did so for 197 of 206, or 95.63%. Review late deliveries with Prairie Crunch. For missing stock, start with Cocoa Ridge and Harvest Hollow. Across the warehouse, the snapshot contains 1,006 orders delivered on time in full, 229 completed late and 32 still short. Only delivered quantities count, and a partial delivery cannot cancel a shortage on another line.

For a pick request, send an authenticated GET to `/api/SC/holiday-rush/lots/PART001?asOf=2026-12-11`. The default site is `LOC-WARE-001`. The API returns the earliest positive-quantity lot whose expiry is after the entire three-week shipping window, with a stable lot-ID tie break. No available lot produces a JSON null. An invalid date returns HTTP 400. Sixteen of the 24 catalog products have a safe pick on December 11.

The **Outdoor humidity** panel displays readings with their real UTC timestamps. Relative humidity at or above 85% opens a native issue for the warehouse. The issue asks staff to check indoor conditions in the drafty bays. A reading at or below 75% closes the episode. Repeated and out-of-order observations cannot reopen it. The two thresholds are operational settings chosen for this demonstration.

To refresh the weather without rebuilding supplier data, run these commands from the project directory.

```sh
python3 scripts/weather.py > /tmp/holiday-weather.json
docker cp /tmp/holiday-weather.json "$IRIS_CONTAINER:/tmp/rush-weather.json"
docker exec -i "$IRIS_CONTAINER" iris session IRIS -U SC <<'IRIS'
do ##class(%SYS.Python).Import("runpy")."run_path"("/tmp/holiday-rush/scripts/ingest_weather.py")
do $system.Status.DisplayError(##class(%DeepSee.Utils).%BuildCube("RushWeather"))
halt
IRIS
```

## Can we cover more Christmas orders?

On December 11, Sam can reserve today's safe stock for 146 open orders with committed ship dates through December 24. All 36 orders due by Monday, December 14 keep their original decisions. The constraint is candy cane packs. Of the 70 usable packs, the protected orders take 55.

| Plan | Complete orders | Baskets | Order value covered |
| --- | ---: | ---: | ---: |
| Earliest committed date first | 82 | 162 | $8,163.38 |
| OpenEvolve proposal | 89 | 182 | $9,058.18 |

**[Call the supplier before switching.](#which-shipment-needs-a-call)** OpenEvolve adds 14 orders but displaces seven due December 15–16. Those seven bookings belong to six customers. Hearthside Gifts has two of them. If the supplier can deliver seven usable packs before packing, Sam can reach the same count of 89 complete orders and retain every date-priority booking. The [ship-date forecast](#keep-all-bookings) keeps the same 182 baskets and covers $30 more in order value.

### How many packs should Sam request?

Sam wants to fill 89 orders. If one ten-pack lot goes on hold, the date-priority plan covers 77. Ask for **12 usable packs** to add 12 orders without displacing any of those 77. If the supplier can deliver only **10**, Sam can still reach 89 by moving two later bookings, as long as the team can still change bookings after Dec 14. Extending that promise through Dec 15 removes this option.

| Decisions fixed through | Held candy lot | Date priority | Most orders from stock | Extra packs to reach 89 after replanning | Extra packs keeping every date-priority booking |
| --- | --- | ---: | ---: | ---: | ---: |
| Dec 14 | None | 82 | 89 | 0 | 7 |
| Dec 14 | Any one | 77 | 79 | 10 | 12 |
| Dec 15 or 16 | None | 82 | 82 | 7 | 7 |
| Dec 15 or 16 | Any one | 77 | 77 | 12 | 12 |

The hold is applied **before** computing the date-priority bookings. Both filled and waiting decisions through the chosen date then stay fixed. With Dec 14 protected, 36 orders consume 55 of 70 packs. Of the remaining orders, 38 need no candy, and 23 need just one pack each. That gives an upper bound of 36 + 38 + 15 = **89** complete orders, or **79** after holding ten packs. The policy reaches the bound in all [24 date and lot combinations](verification/restock.csv).

To test another target, run these commands after [setting the dataset path](#verify-without-a-model).

```sh
python3 scripts/restock.py "$RUSH_DATASET" --target 89 > restock.csv
python3 tests/check_restock.py "$RUSH_DATASET" restock.csv
```

The [calculator](scripts/restock.py) prices the cheapest remaining orders in packs. The [independent check](tests/check_restock.py) rebuilds demand from sales lines and computes the minimum packs for each order count by dynamic programming. It also checks every policy selection against stock. An `unreachable` cell means too many decisions are fixed to hit that target. For immediate packing on Dec 11, only candy is scarce. If another part runs short, the calculator stops. Count deliveries only after receiving and inspecting them.

### Keep all bookings

Select **Dec 14**, **No hold** and **7** extra packs in **What if a delivery arrives?**. Sam can keep every one of the 82 original bookings and add seven orders. The same calculation runs under **Keep all bookings → Optimize for each ship date** in the [review sheet](#open-the-review-sheet). Search there for `d45bc476` to check that the December 15 booking stays covered.

| Seven extra candy packs | Complete orders | Baskets | Order value covered |
| --- | ---: | ---: | ---: |
| Earlier one-pack additions first | 89 | 179 | $8,923.21 |
| OpenEvolve receipt benchmark | 89 | 182 | $9,083.18 |
| Ship-date optimizer | 89 | 182 | $9,088.18 |

The extra three baskets and $164.97 in face value come from changing **which waiting orders** enter the plan. Four of the seven additions change. For example, `3f8e7f17` due Dec 17 still waits while `75fdec50` due Dec 24 gains a place. Review urgency with the team before approving the mix. Expand **Earlier one-pack orders first** to compare IDs. **Forecast orders** exports the proposed additions separately. Each slider position recalculates from the original bookings.

#### When should Sam stop buying candy?

| Extra candy budget | Extra used | Complete orders | Baskets | Order value covered |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 82 | 162 | $8,163.38 |
| 14 | 14 | 96 | 196 | $9,748.04 |
| 25 | 25 | 104 | 211 | $10,582.89 |
| 121 | 121 | 142 | 299 | $15,227.01 |
| 122 | 122 | 143 | 299 | $15,222.01 |
| 126 | 126 | 143 | 301 | $15,301.99 |
| 129 | 126 | 143 | 301 | $15,301.99 |

**122** is the smallest delivery that reaches 143 orders. At that step one more completed order takes priority over $5 of face value. Four more packs unlock two more baskets. The remaining three packs buy no improvement until another ingredient arrives.

To pack everything **on Dec 11**, 129 extra candy packs cover the gap. **Picking on ship dates** also requires 10 fresh gingerbread packs. Orders shipping from Dec 14 need 150 packs of PART004. The 93 packs expiring Jan 4 have only 21 days left on Dec 14, leaving 140 eligible packs. Each waiting order uses at most four gingerbread packs, so at least three orders must wait without fresh gingerbread. The 143-order plan attains this bound.

The [shared solver](scripts/receipts.js) freezes priority bookings and protected waits. For each date it compares all remaining demand with the lots clearing that date’s 21-day exclusion. A reverse-date dynamic program tracks candy used and the perishable units saved by leaving orders out. It maximizes complete orders, then baskets, then cents. Ties favor lower candy consumption, then an earlier sum of ship dates. The optimization is unavailable when candy itself expires too early, more than one other component binds, or the original bookings cannot ship safely.

These are independent forecasts at order face value. Assume no other withdrawals, with new candy available by the first additional pick and eligible through Dec 24. No new stock enters a pick list. Inspect deliveries, record the lots and rerun before dispatch. The [independent check](tests/check_receipts.py) uses a forward knapsack and simulates earliest-expiry-first picking for every quantity. [Reproduce the OpenEvolve benchmark](evolution/README.md#benchmark-a-delivery-after-booking).

### How many stores need a call?

Count customers by ID. With priority through Dec 14 and no lot on hold, orders `7061253e` and `88baa875` both belong to Hearthside Gifts (`CUST003`). In **Who needs a call?**, Sam sees both orders together. Switching to **Fewest deferrals** preserves the bookings at Main Street Market and Giftly Online.

| Stock on hand | Customers to call | Deferred orders | Complete orders | Baskets | Value covered |
| --- | ---: | ---: | ---: | ---: | ---: |
| OpenEvolve | 6 | 7 | 89 | 182 | $9,058.18 |
| Fewest deferrals | 4 | 5 | 89 | 180 | $8,978.20 |

Use **Customer list** for deferred bookings and **Ship-date picks** for the selected alternative. Keep the files with the same plan name. The browser joins `salesOrders.CustomerId` to `customers.ID`, groups callbacks by account, and assigns eligible lots in ship-date order. The solver minimizes displaced **orders**. The customer count is a measured result of that choice. The delivery slider only affects the forecast below.

#### What changes if a shipment arrives?

Sam can also hold the **order count** at 89 while minimizing the number of original bookings to defer. This decision is available in the [browser planner](demo/index.html) when the incoming packs alone cannot close the gap. Move the slider to 0, then expand **Reach 89 orders with 5 deferrals** to see exactly which bookings would change.

| Extra usable packs | Original orders kept | New orders | Deferred | Baskets | Order value covered |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 77 | 12 | 5 | 180 | $8,978.20 |
| 2 | 79 | 10 | 3 | 182 | $9,083.18 |
| 4 | 81 | 8 | 1 | 181 | $9,008.19 |

With no delivery, keeping the two extra bookings costs two baskets and $79.98 of coverage compared with the OpenEvolve plan. To see why five deferrals are unavoidable, look at the four largest movable orders. Together they release 4 + 2 + 2 + 2 packs. Four replacements consume at least four packs, leaving at most six for the seven additional orders. A fifth deferral releases the last net pack. With four incoming packs, moving just **76eb37dc** frees four more for eight new orders.

The browser fixes decisions through the priority date and uses a 0/1 dynamic program over the remaining order count and candy stock. It keeps as many date-priority bookings as possible, then maximizes baskets and order value in that order. A plan with fewer deferrals can have a lower total value. The option stays hidden if another component could constrain the result. The [independent checker](tests/check_demo.py) bounds the minimum by pack sizes and enumerates the possible deferrals and replacement mixes for every shortage setting.

#### Could Sam make one fewer call?

With **Dec 14** and **No hold**, click **Compare calls with 2 extra packs** under **What if a delivery arrives?**. Sam is deciding which customers to ask for a delay if the supplier confirms two more usable packs. Both options fill 89 orders, keep 79 of the 82 existing bookings, add 10 and consume 72 candy cane packs.

| Three orders would wait | Stores to call | Baskets | Order value covered |
| --- | ---: | ---: | ---: |
| Favor baskets | 3 | 182 | $9,083.18 |
| Group calls by store | 2 | 180 | $9,013.20 |

Toggle **Group calls by store**. Keep Corner Pantry’s order `ba8bcb1f` and move Hearthside Gifts’ `88baa875` instead. Both need two packs. Sam can discuss both Hearthside bookings in one call, saving a call at the cost of two baskets and $69.98 in order value. The forecast leaves current inventory and both dispatch CSVs unchanged.

Why two calls? The extra packs cover two of the seven additional orders. Each displaced order needs a replacement costing at least one pack. Evergreen Grocers can free at most three net packs and Hearthside Gifts two. No single customer frees the five still needed. The planner shows the switch only when an equal-pack exchange reaches that lower bound. The [independent check](tests/check_demo.py) tries every subset of customers and verifies the replacement orders against the component bills.

### Open the review sheet

After installation, run the following commands from the project directory. The [Embedded Python report](scripts/wave.py) reads live SCO lots and the pinned sales orders and component bills. It assumes immediate packing at the snapshot date, no incoming supplies and no additional reservations. It excludes partial shipments. The seven simulated pickups below are a **separate** exercise using the same inventory.

```sh
docker exec -i "$IRIS_CONTAINER" iris session IRIS -U SC <<'IRIS'
do ##class(%SYS.Python).Import("runpy")."run_path"("/tmp/holiday-rush/scripts/wave.py")
halt
IRIS
mkdir -p review
docker cp "$IRIS_CONTAINER:/tmp/rush-wave/." review/
```

Open `review/index.html` locally. It opens on the 21 affected orders. Filter by Defer, Add or Protected, or search by order ID. Use only one pick list at a time. Each CSV contains the component, lot ID, quantity and expiration for every allocation. Both plans take the earliest eligible lot first, excluding everything expiring through January 1.

### Verify without a model

The [recorded run](verification/wave.json) uses a [four-weight policy](evolution/README.md) selected in 24 OpenEvolve iterations on closed orders. To try the report without Docker or reproduce the numerical checks, use Python 3.9+ from the project directory.

```sh
git clone https://github.com/isc-chlangle/sc-developer-contest-setup.git /tmp/holiday-sco-case
git -C /tmp/holiday-sco-case checkout --detach 90f15b90705043aab2cd79092db925acc3604a62
export RUSH_DATASET=/tmp/holiday-sco-case/dataset
python3 scripts/wave.py "$RUSH_DATASET" review-csv
python3 tests/check_wave.py "$RUSH_DATASET" review-csv
python3 evolution/replay.py
python3 -m unittest discover -s tests
```

Run the same independent checker against `review` to verify the SCO export. It reconstructs component demand from individual sales lines and checks all 629 baseline and 696 proposed lot draws. It also checks all 15 slider settings against the original component requirements. On this particular snapshot only PART001 binds. A separate 0/1 dynamic program on the remaining 15 packs confirms the proposal reaches the maximum complete orders, then baskets, then value with the protected set fixed. Other inventory mixes can have multiple constraints and carry no such guarantee.

## Which pickups can leave today?

A warehouse can have a safe lot for every ingredient and still run out before filling a truck. The [pickup sheet](scripts/pickups.csv) adds seven original, simulated customer requests to the December 11 snapshot. To print a pick list, run this after installation.

```sh
docker exec -i "$IRIS_CONTAINER" iris session IRIS -U SC <<'IRIS'
do ##class(%SYS.Python).Import("runpy")."run_path"("/tmp/holiday-rush/scripts/dispatch.py")
halt
IRIS
```

[The planner](scripts/dispatch.py) uses the contest bill of materials (`BOM.csv`) and live SCO inventory. It checks each pickup in time order, skips lots expiring through January 1, 2027, and prints the lot ID and units to take, earliest expiry first. It only allocates complete orders in memory. The plan makes no changes to stock.

At 08:30, H-101 uses 40 of the 70 safe candy cane packs. At 09:00, H-102 needs 32. Hold the whole order and call that customer. The 30 packs left can still cover H-103 and H-104. To release all seven orders without displacing those pickups, replenish **32** packs in total. The shortfall printed beside an order is measured at its own pickup time.

| Pickup | Order | Baskets | Decision |
| --- | --- | ---: | --- |
| 08:30 | H-101 | 20 | Pack |
| 09:00 | H-102 | 16 | Hold, short 2 units of PART001 at 09:00 |
| 10:15 | H-103 | 18 | Pack |
| 11:45 | H-104 | 6 | Pack |
| 13:00 | H-105 | 70 | Pack |
| 15:30 | H-106 | 30 | Pack |
| 16:00 | H-107 | 5 | Pack |

The reference run packs **149 baskets** and holds **16**. To try a smaller order, change H-102 in a local copy of the CSV to 15 baskets and copy it into the running container with `docker cp scripts/pickups.csv "$IRIS_CONTAINER:/tmp/holiday-rush/scripts/pickups.csv"`. Run the planner again. H-102 now clears, but consumes the remaining 30 packs. H-103 and H-104 must wait, so the new plan packs only 140 baskets.

## Install the lot picker with IPM

Use the [crunchco-lots 1.0.0 archive](ipm/crunchco-lots-1.0.0.tgz) for the read-only part of the inventory API. It contains [Rush.Lots](src/Rush/Lots.cls), its IPM manifest and the MIT license. It needs the SCO inventory tables in **SC**. It does not import records, open a web route or start a production. Choose a separate instance from the full application above, which already includes this class.

On an SCO container with IPM enabled in SC, set `IRIS_CONTAINER` to its container name. From the repository root, run:

```sh
docker cp ipm/crunchco-lots-1.0.0.tgz "$IRIS_CONTAINER:/tmp/crunchco-lots-1.0.0.tgz"
docker exec -i "$IRIS_CONTAINER" iris session IRIS -U SC <<'IRIS'
zpm "load /tmp/crunchco-lots-1.0.0.tgz"
zpm "list"
write ##class(Rush.Lots).Next("PART004","LOC-WARE-001",$zdateh("2026-12-11",3)).%ToJSON(),!
halt
IRIS
```

Look for `Activate SUCCESS` and `crunchco-lots 1.0.0`. An empty warehouse returns `"lot":null`. With the contest inventory, the result changes when the same batch crosses the three-week cutoff:

| Ship date | Exclude through | First eligible expiry | Units |
| --- | --- | --- | ---: |
| Dec 10 | Dec 31 | Jan 1 | 70 |
| Dec 11 | Jan 1 | Jan 4 | 93 |

A packer needs more than 21 calendar days remaining. Even a lot expiring at 11:05 on day 21 stays out. The API breaks ties by lot ID. This is the policy used by this application.

### Reproduce from a clean image

With Python 3, curl, Git and Docker, run these commands from the repository root. The [verifier](tests/check_ipm.py) starts a temporary container with networking disabled and no published ports. It checks the pinned installer and inventory hashes, installs IPM 0.10.11 in `%SYS`, maps it to `SC`, then loads the published archive into SC. It checks that the class appeared, imports the contest data and compares the responses with the CSV rows. It stops and removes its container on exit.

```sh
(
  set -eu
  work=$(mktemp -d)
  trap 'rm -rf "$work"' EXIT
  git clone -q --no-checkout https://github.com/isc-chlangle/sc-developer-contest-setup.git "$work/setup"
  git -C "$work/setup" checkout -q --detach 90f15b90705043aab2cd79092db925acc3604a62
  curl -fsSL https://pm.community.intersystems.com/packages/zpm/0.10.11/installer -o "$work/ipm.xml"
  docker pull containers.intersystems.com/intersystems/supplychainorchestrator-community:2026.1-1.7.3
  python3 tests/check_ipm.py "$work/setup/dataset" "$work/ipm.xml"
)
```

[The recorded run](verification/ipm.json) matched all 242 distinct requests. It checked all 24 products on December 11, tested 21 and 22 days before each of the 120 expiry timestamps, and covered a missing site and product. Repeated inputs count once.

To rebuild, copy [module.xml](module.xml), `LICENSE` and `src/Rush/Lots.cls` to `/tmp/crunchco` with their relative paths intact. In a fresh IPM-enabled SC namespace run `zpm "load /tmp/crunchco"` then `zpm "package crunchco-lots -path /tmp/dist/crunchco-lots-1.0.0"`. IPM adds the `.tgz` extension. The installation above uses the archive directly and requires no registry account.

## Verification

The [native HTTP report](verification/native-http.json) records a test of all 24 catalog products, the six supplier KPI numerators and denominators, the invalid-date response, and the weather KPI. The [alert replay](verification/alerts.json) exercised two high-humidity episodes, recovery, and duplicate delivery under a rolled-back transaction. The [independent reference](verification/reference-20261211.json) calculates expected values directly from the organizer's CSVs. To recompute it, run `python3 scripts/reference.py /tmp/holiday-sco-case/dataset`.

The supplier KPI is available at `/api/SC/scbi/v1/kpi/values/RushSupplierOTIF?expandDimension=supplier`. SCO's KPI endpoint returns whole percentages and supplies its exact numerator and denominator. The dashboard displays percentages with two decimal places. The weather KPI is available at `/api/SC/scbi/v1/kpi/values/RushOutdoorHumidity`.

The earlier installation check used a fresh official container on ARM64. The ship-date receipt update was tested with the pinned CSV inputs and the generated review sheet. All four dashboard pivots and the item breakdown ran there. The earlier authenticated checks cover the inventory and Business KPI endpoints.

## Technology Bonus Table

| Bonus Title | Proof | Added |
| --- | --- | --- |
| Build Your Own Dataset | [Original pickup orders](scripts/pickups.csv) feed the [dispatch planner](scripts/dispatch.py). [Reproduce the seven decisions](#which-pickups-can-leave-today). | + |
| Business Intelligence Visualization | [Tableau workbook](bi/tableau/Receiving.twbx) with a Hyper extract of [SCO purchase lines](scripts/backlog.py). Filter by supplier and urgency to trace the overdue candy shipment. [Steps](#decide-in-tableau) · [Checks](verification/tableau.json) | + |
| Embedded Python | [Order loader](scripts/refresh_iris.py) computes 1,267 due orders using native SCO data. [Reservations](scripts/wave.py) and [dispatch](scripts/dispatch.py) query live lots in SC. | + |
| Docker Container Usage | [Compose configuration](compose.yaml), [installation commands](#run-on-a-local-contest-instance) and [warehouse task](#which-pickups-can-leave-today). | + |
| IPM Package Deployment | [IPM archive on GitHub](ipm/crunchco-lots-1.0.0.tgz) for the SCO lot picker · [Install with zpm load](#install-the-lot-picker-with-ipm) · [242 CSV checks](verification/ipm.json). Distributed directly from this repository. | + |
| Online Demo | [Dispatch planner](https://rawcdn.githack.com/renaesop/crunchco-holiday-rush/a9b18c1cf7355ccda316aea80e5f694b14ec1ed8/demo/index.html) · No login. Review supplier shortages, check lot eligibility, replay a humidity incident or change the dispatch plan. [Walkthrough](#try-a-stock-decision-in-the-browser) · [Browser checks](verification/demo.json) | + |
| Implement an InterSystems Community Idea | [DPI-I-710 · Run IRIS BI from Streamlit](https://ideas.intersystems.com/ideas/DPI-I-710). Sam can switch between missing deliveries and late arrivals. [Try it](#who-should-sam-call-first) · [Native pivot execution](src/Rush/ReceivingBI.cls) · [Streamlit](bi/receiving.py) · [Live result](verification/receiving.png) | + |
| Find a Bug in Supply Chain Orchestrator | [#120 · Zero shortages appear as equal pie slices](https://github.com/intersystems-community/sco-bug-reports/issues/120) · [#121 · The 100% stacked chart keeps the order-count unit](https://github.com/intersystems-community/sco-bug-reports/issues/121) | + |
| Complete the Survey | | |
| First Article on Developer Community | | |
| Second Article on Developer Community | | |
| Video | [Monday receiving review · 51 seconds, English captions](https://raw.githubusercontent.com/renaesop/crunchco-holiday-rush/main/verification/monday.mp4). Sam finds an order that would lose its stock and tests deliveries of seven and fourteen packs. [Video file](verification/monday.mp4) | + |

## Data and tools

Supply-chain records come from the organizer's [contest dataset](https://github.com/isc-chlangle/sc-developer-contest-setup). Outdoor humidity is provided by [Open-Meteo](https://open-meteo.com/). The contest snapshot uses simulated commercial data. OpenAI Codex helped write and test this entry. OpenEvolve and a local Qwen model suggested the reservation weights. No model runs in SCO.
