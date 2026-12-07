"""Inside SC, consume normalized weather from the external adapter's staged JSON."""
import json
import os
from pathlib import Path
import iris

observation = json.loads(Path(os.environ.get("RUSH_WEATHER_FILE","/tmp/rush-weather.json")).read_text())
print(iris.cls("Rush.WeatherService").Feed(json.dumps(observation)))
