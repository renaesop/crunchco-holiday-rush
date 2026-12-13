Class Rush.WarehouseDashboard Extends %DeepSee.UserLibrary.Container
{
XData Contents [ XMLNamespace = "http://www.intersystems.com/deepsee/library" ]
{
<items>
<pivot xmlns="http://www.intersystems.com/deepsee/library" name="Supplier reliability" folderName="Holiday Rush" cubeName="RushSupplier" caption="Due purchase orders by supplier" shared="true" public="true" rowHeaderStyle="" showEmptyRows="false">
  <rowLevel spec="[Vendor].[H1].[Name].Members" text="Supplier"/>
  <columnLevel spec="[Measures].[%COUNT]" text="Due orders"/>
  <columnLevel spec="[Measures].[TimelyOrders]" text="On time in full"/>
  <columnLevel spec="[Measures].[OTIFPercent]" text="On time in full (%)"/>
</pivot>
<pivot xmlns="http://www.intersystems.com/deepsee/library" name="Order outcomes" folderName="Holiday Rush" cubeName="RushSupplier" caption="Where receipts fall short" shared="true" public="true">
  <rowLevel spec="[Outcome].[H1].[Outcome].Members" text="Outcome"/>
  <columnLevel spec="[Measures].[%COUNT]" text="Orders"/>
</pivot>
<pivot xmlns="http://www.intersystems.com/deepsee/library" name="Outdoor humidity" folderName="Holiday Rush" cubeName="RushWeather" caption="Outdoor RH by observation time (UTC)" shared="true" public="true">
  <rowLevel spec="[Observed].[H1].[Time].Members" text="Observed UTC"/>
  <columnLevel spec="[Measures].[PeakHumidity]" text="Outdoor relative humidity (%)"/>
</pivot>
<pivot xmlns="http://www.intersystems.com/deepsee/library" name="Shelf life" folderName="Holiday Rush" cubeName="RushStock" caption="Warehouse stock by remaining shelf life" shared="true" public="true">
  <rowLevel spec="[Disposition].[H1].[Band].Members" text="Shelf life"/>
  <columnLevel spec="[Measures].[%COUNT]" text="Lots"/>
  <columnLevel spec="[Measures].[Packs]" text="Packs"/>
  <columnLevel spec="[Measures].[StockPct]" text="Packs (%)"/>
</pivot>
<pivot xmlns="http://www.intersystems.com/deepsee/library" name="Packs by item" folderName="Holiday Rush" cubeName="RushStock" caption="Shelf life by item, in packs" shared="true" public="true">
  <rowLevel spec="[Item].[H1].[Part].Members" text="Item"/>
  <columnLevel spec="[Measures].[Expired]" text="Expired"/>
  <columnLevel spec="[Measures].[OnHold]" text="Hold 0-21 days"/>
  <columnLevel spec="[Measures].[Shippable]" text="Ship 22+ days"/>
</pivot>
<dashboard xmlns="http://www.intersystems.com/deepsee/library" name="Monday receiving" folderName="Holiday Rush" title="CrunchCo warehouse" description="Review supplier reliability, incomplete receipts, shelf life and outdoor humidity before assigning warehouse work." shared="true" public="true" gridRows="10" gridCols="12" showTitleBar="true">
  <widget name="Suppliers" type="pivot" title="Supplier delivery reliability" dataSource="Holiday Rush/Supplier reliability.pivot" homeRowL="0" homeColL="0" colSpanL="7" rowSpanL="6" showToolbar="true"/>
  <widget name="OpenOrders" type="pivot" title="Order outcomes" dataSource="Holiday Rush/Order outcomes.pivot" homeRowL="0" homeColL="7" colSpanL="5" rowSpanL="5" showToolbar="true"/>
  <widget name="Humidity" type="pivot" title="Outdoor relative humidity (%)" dataSource="Holiday Rush/Outdoor humidity.pivot" homeRowL="5" homeColL="7" colSpanL="5" rowSpanL="5" showToolbar="true"/>
  <widget name="Stock" type="pivot" title="Shelf life at dispatch (packs)" dataSource="Holiday Rush/Shelf life.pivot" homeRowL="6" homeColL="0" colSpanL="7" rowSpanL="4" showToolbar="true"/>
</dashboard>
</items>
}
}
