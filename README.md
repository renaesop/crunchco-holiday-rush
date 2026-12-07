# Holiday Rush for CrunchCo

**TL;DR** Warehouse staff can see which suppliers deliver complete orders on time, find the earliest safe shipping lot, and open a humidity incident before damp weather damages stock. The app runs in the SC namespace of InterSystems Supply Chain Orchestrator Community Edition. It installs an IRIS dashboard, two Business KPIs, an authenticated inventory API, and a weather integration service.

## Run on a local contest instance

You need Docker for Linux containers, Git, Bash and Python 3. Run the commands from this repository on Linux or macOS. The installation imports the CrunchCo records into a dedicated SCO Community Edition 2026.1-1.7.3 instance.

1. Start the official SCO image and bind its web portal to localhost. Wait until the container log shows `Interoperability System Startup Complete`. Press Ctrl-C to leave the log viewer. Docker keeps the container running in the background.

   ```sh
   export IRIS_CONTAINER=crunchco-holiday-rush
   docker run --detach --name "$IRIS_CONTAINER" --publish 127.0.0.1:52773:52773 \
     containers.intersystems.com/intersystems/supplychainorchestrator-community:2026.1-1.7.3
   docker logs --follow "$IRIS_CONTAINER"
   ```

2. Run the installer. It downloads the organizer's pinned snapshot (`90f15b9`), imports the nine source tables and installs the dashboard, KPIs, API and humidity service. The weather adapter uses Open-Meteo's current outdoor humidity for the coordinates of CrunchCo's Harrisburg warehouse. Its UTC observation time is independent of the December 11 inventory snapshot.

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

## A Monday morning in receiving

Start with **Supplier delivery reliability** on the dashboard. Prairie Crunch Snacks supplied every line on time for 111 of 199 due orders, or 55.78%. Ribbon & Box Packaging did so for 197 of 206, or 95.63%. Contact Prairie Crunch first about incomplete receipts. Across the warehouse, the snapshot contains 1,006 orders delivered on time in full, 229 completed late and 32 still short. Only delivered quantities count, and a partial delivery cannot cancel a shortage on another line.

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

## Verification

The [native HTTP report](verification/native-http.json) records a test of all 24 catalog products, the six supplier KPI numerators and denominators, the invalid-date response, and the weather KPI. The [alert replay](verification/alerts.json) exercised two high-humidity episodes, recovery, and duplicate delivery under a rolled-back transaction. The [independent reference](verification/reference-20261211.json) calculates expected values directly from the organizer's CSVs. To recompute it, run `python3 scripts/reference.py /tmp/holiday-sco-case/dataset`.

The supplier KPI is available at `/api/SC/scbi/v1/kpi/values/RushSupplierOTIF?expandDimension=supplier`. SCO's KPI endpoint returns whole percentages and supplies its exact numerator and denominator. The dashboard displays percentages with two decimal places. The weather KPI is available at `/api/SC/scbi/v1/kpi/values/RushOutdoorHumidity`.

The installer was also run end to end in a fresh official container on ARM64. All three dashboard pivots executed there, and the inventory and Business KPI endpoints passed the same authenticated checks.

## Technology Bonus Table

| Technology | Implementation | How to verify |
| --- | --- | --- |
| Embedded Python | [Order fact loader](scripts/refresh_iris.py) uses `iris.sql` inside the SC namespace to compare each order line against actual receipts. | The installer prints the number of due orders. The supplied snapshot produces 1,267. |
| Business Intelligence Visualization | [Warehouse dashboard and pivots](src/Rush/WarehouseDashboard.cls) display supplier performance, receipt outcomes and warehouse humidity from two native cubes. | Open **Holiday Rush → Monday receiving** in Analytics. Compare the supplier rows with the [reference calculation](verification/reference-20261211.json). |

## Data and tools

Supply-chain records come from the organizer's [contest dataset](https://github.com/isc-chlangle/sc-developer-contest-setup). Outdoor humidity is provided by [Open-Meteo](https://open-meteo.com/). The contest snapshot uses simulated commercial data. An OpenAI assistant helped write and test this entry.
