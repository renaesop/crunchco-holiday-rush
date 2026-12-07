"""Fetch public outdoor RH for the contest warehouse. Print a normalized JSON observation."""
import json
from datetime import datetime, timezone
from urllib.request import Request, urlopen

# Coordinates for LOC-WARE-001 come from the organizer's locations.csv.
SOURCE = "https://api.open-meteo.com/v1/forecast?latitude=40.264070&longitude=-76.795410&current=relative_humidity_2m&timezone=GMT"

def observation():
    request = Request(SOURCE, headers={"User-Agent": "CrunchCoHolidayRush/1.0"})
    with urlopen(request, timeout=20) as response:
        weather = json.load(response)
    if weather["utc_offset_seconds"] != 0 or weather["current_units"]["relative_humidity_2m"] != "%":
        raise ValueError("Unexpected weather feed timezone or humidity unit")
    current = weather["current"]
    humidity = current["relative_humidity_2m"]
    if not isinstance(humidity, (int,float)) or not 0 <= humidity <= 100:
        raise ValueError("Missing or invalid relative humidity")
    stamp = datetime.fromisoformat(current["time"]).replace(tzinfo=timezone.utc)
    return {"site": "LOC-WARE-001", "stamp": stamp.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "humidity": humidity, "source": "Open-Meteo current outdoor relative humidity (2 m)"}

if __name__ == "__main__":
    print(json.dumps(observation()))
