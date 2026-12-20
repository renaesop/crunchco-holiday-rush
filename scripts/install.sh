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
# The IRIS service runs as a different user. Normalize only the staged copies
# inside the private temporary directory, including on umask 077 checkouts.
mkdir -p "$work/src/Rush" "$work/scripts"
cp "$root"/src/Rush/*.cls "$work/src/Rush/"
for suffix in py mac json html csv js; do
    cp "$root"/scripts/*."$suffix" "$work/scripts/"
done
chmod -R a+rX "$work/src" "$work/scripts" "$work/stage" "$work/weather.json"
docker exec "$container" mkdir -p /tmp/holiday-rush/src /tmp/holiday-rush/scripts /tmp/rush-input
docker cp "$work/src/." "$container:/tmp/holiday-rush/src/"
docker cp "$work/scripts/." "$container:/tmp/holiday-rush/scripts/"
docker cp "$work/stage/." "$container:/tmp/rush-input/"
docker cp "$work/weather.json" "$container:/tmp/rush-weather.json"

# The interactive IRIS shell can exit 0 after a failed statement. Require
# explicit success from both statements before entering the next namespace.
install_phase() {
    local namespace=$1
    local log="$work/phase.log"
    docker exec -i "$container" iris session IRIS -U "$namespace" | tee "$log"
    if ! grep -Fxq 'RUSH-LOADED' "$log" || ! grep -Fxq 'RUSH-INSTALLED' "$log"; then
        echo "IRIS installation failed in $namespace. Check the preceding log." >&2
        exit 1
    fi
}
install_phase SC <<'IRIS'
set s=$system.OBJ.LoadDir("/tmp/holiday-rush/src/Rush","ck") if s=1 { write !,"RUSH-LOADED",! } else { do $system.Status.DisplayError(s) halt }
set s=##class(Rush.Setup).Install() if s=1 { write !,"RUSH-INSTALLED",! } else { do $system.Status.DisplayError(s) halt }
halt
IRIS
install_phase %SYS <<'IRIS'
set s=$system.OBJ.Load("/tmp/holiday-rush/scripts/bind_rest.mac","ck") if s=1 { write !,"RUSH-LOADED",! } else { do $system.Status.DisplayError(s) halt }
set s=$$Bind^RushBind() if s=1 { write !,"RUSH-INSTALLED",! } else { do $system.Status.DisplayError(s) halt }
halt
IRIS
