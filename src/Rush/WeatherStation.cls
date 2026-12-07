Class Rush.WeatherStation Extends %Persistent
{
Property Site As %String [ Required ];
Property LastStamp As %String(MAXLEN = 20);
Property Humidity As %Numeric(MINVAL = 0, MAXVAL = 100);
Property ActiveIssue As %String;
Index SiteKey On Site [ IdKey ];
}
