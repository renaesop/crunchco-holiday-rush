Class Rush.StockCube Extends %DeepSee.CubeDefinition [ DependsOn = Rush.StockFact ]
{
XData Cube [ XMLNamespace = "http://www.intersystems.com/deepsee" ]
{
<cube xmlns="http://www.intersystems.com/deepsee" name="RushStock" displayName="Warehouse shelf life" sourceClass="Rush.StockFact">
  <dimension name="Disposition" type="data"><hierarchy name="H1"><level name="Band" sourceProperty="ShelfBand"/></hierarchy></dimension>
  <dimension name="Item" type="data"><hierarchy name="H1"><level name="Part" sourceProperty="Component"/></hierarchy></dimension>
  <measure name="Packs" sourceProperty="Packs" aggregate="SUM"/>
  <measure name="StockPct" displayName="Packs (%)" sourceProperty="PctOfStock" aggregate="SUM" formatString="#.##"/>
  <measure name="Expired" sourceExpression="$select(%source.ShelfBand=&quot;Expired&quot;:%source.Packs,1:0)" aggregate="SUM"/>
  <measure name="OnHold" sourceExpression="$select(%source.ShelfBand=&quot;Hold 0-21 days&quot;:%source.Packs,1:0)" aggregate="SUM"/>
  <measure name="Shippable" sourceExpression="$select(%source.ShelfBand=&quot;Ship 22+ days&quot;:%source.Packs,1:0)" aggregate="SUM"/>
</cube>
}
}
