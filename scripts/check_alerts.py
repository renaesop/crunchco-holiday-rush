"""Runs in an outer IRIS transaction in the isolated contest database."""
import json
import iris
service = iris.cls("Rush.WeatherService")
values = [(45,"unchanged"),(85,"opened"),(91,"unchanged"),(79,"unchanged"),(75,"closed"),(88,"opened")]
actions = []
for hour, (humidity, expected) in enumerate(values):
    stamp = f"2099-01-01T{hour:02}:00:00Z"
    payload = dict(site="LOC-WARE-001", stamp=stamp, humidity=humidity, source="QA replay, rolled back")
    data = iris.cls("%DynamicObject")._FromJSON(json.dumps(payload))
    result = json.loads(service.Observe(data)._ToJSON())
    assert result["action"] == expected, result
    if expected == "opened":
        if len(actions)>1:
            assert result["activeIssue"] != first_issue
        else:
            first_issue = result["activeIssue"]
    if expected == "closed":
        records = list(iris.sql.exec("SELECT status, resolutionType FROM SC_Data.Issue WHERE uid=?", first_issue))
        assert records == [["closed", "noLongerValid"]], records
    repeat = json.loads(service.Observe(data)._ToJSON())
    assert repeat["action"] == "ignored duplicate or older observation"
    actions.append(dict(humidity=humidity,action=expected,duplicateSuppressed=True))
print("RUSH_ALERT_VERIFIED="+json.dumps(actions))
