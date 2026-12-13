#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -gt 1 ]; then
    echo "Usage: install.sh [/path/to/organizer/dataset]" >&2
    exit 2
fi
root=$(cd "$(dirname "$0")/.." && pwd)
container=${IRIS_CONTAINER:-holiday-sco}
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
if [ "$#" -eq 0 ]; then
    snapshot=90f15b90705043aab2cd79092db925acc3604a62
    git clone --quiet --no-checkout https://github.com/isc-chlangle/sc-developer-contest-setup.git "$work/organizer"
    git -C "$work/organizer" checkout --quiet --detach "$snapshot"
    dataset="$work/organizer/dataset"
else
    dataset=$1
fi
python3 "$root/scripts/stage.py" "$dataset" "$work/stage"
cp "$dataset/BOM.csv" "$dataset/salesOrders.csv" "$dataset/salesOrderLines.csv" "$work/stage/"
if [[ -n "${RUSH_WEATHER_JSON:-}" ]]; then cp "$RUSH_WEATHER_JSON" "$work/weather.json"; else python3 "$root/scripts/weather.py" > "$work/weather.json"; fi
docker exec "$container" mkdir -p /tmp/holiday-rush/src /tmp/holiday-rush/scripts /tmp/rush-input
docker cp "$root/src/." "$container:/tmp/holiday-rush/src/"
docker cp "$root/scripts/." "$container:/tmp/holiday-rush/scripts/"
docker cp "$work/stage/." "$container:/tmp/rush-input/"
docker cp "$work/weather.json" "$container:/tmp/rush-weather.json"
docker exec -i "$container" iris session IRIS -U SC <<'IRIS'
set s=$system.OBJ.LoadDir("/tmp/holiday-rush/src/Rush","ck") if s'=1 do $system.Status.DisplayError(s) zhalt 1
set s=##class(Rush.Setup).Install() if s'=1 do $system.Status.DisplayError(s) zhalt 1
halt
IRIS
docker exec -i "$container" iris session IRIS -U %SYS <<'IRIS'
set s=$system.OBJ.Load("/tmp/holiday-rush/scripts/bind_rest.mac","ck") if s'=1 do $system.Status.DisplayError(s) zhalt 1
set s=$$Bind^RushBind() if s'=1 do $system.Status.DisplayError(s) zhalt 1
halt
IRIS
