Class Rush.WeatherReading Extends %Persistent
{
Property Site As %String [ Required ];
Property Stamp As %String(MAXLEN = 20) [ Required ];
Property Source As %String(MAXLEN = 120) [ Required ];
Property Humidity As %Numeric(MINVAL = 0, MAXVAL = 100) [ Required ];
Index Observation On (Site, Stamp) [ IdKey ];
}
