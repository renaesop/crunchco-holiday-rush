Class Rush.SupplierCube Extends %DeepSee.CubeDefinition [ DependsOn = Rush.OrderFact ]
{
XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee" name="RushSupplier" displayName="Supplier deliveries in full" sourceClass="Rush.OrderFact">
  <dimension name="Supplier" type="data"><hierarchy name="H1"><level name="Supplier" sourceProperty="Supplier"/></hierarchy></dimension>
  <dimension name="Vendor" type="data"><hierarchy name="H1"><level name="Name" sourceProperty="SupplierName"/></hierarchy></dimension>
  <dimension name="Outcome" type="data"><hierarchy name="H1"><level name="Outcome" sourceProperty="Outcome"/></hierarchy></dimension>
  <dimension name="Day" type="data"><hierarchy name="H1"><level name="Day" sourceProperty="SnapshotDay"/></hierarchy></dimension>
  <measure name="TimelyOrders" sourceProperty="Timely" aggregate="SUM"/>
  <measure name="OTIFPercent" displayName="On time in full (%)" sourceExpression="100*%source.Timely" aggregate="AVG" formatString="#.##"/>
</cube>
}
}
