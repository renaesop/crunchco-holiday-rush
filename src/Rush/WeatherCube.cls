Class Rush.WeatherCube Extends %DeepSee.CubeDefinition [ DependsOn = Rush.WeatherReading ]
{
XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee" name="RushWeather" displayName="Outdoor warehouse humidity" sourceClass="Rush.WeatherReading">
  <dimension name="Site" type="data"><hierarchy name="H1"><level name="Site" sourceProperty="Site"/></hierarchy></dimension>
  <dimension name="Observed" type="data"><hierarchy name="H1"><level name="Time" sourceProperty="Stamp"/></hierarchy></dimension>
  <measure name="PeakHumidity" sourceProperty="Humidity" aggregate="MAX"/>
</cube>
}
}
