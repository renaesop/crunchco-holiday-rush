Class Rush.Kpis Extends %RegisteredObject
{
ClassMethod Install() As %Status
{
    try {
        set supplier={"name":"RushSupplierOTIF","label":"Supplier orders on time in full (%)","description":"Due orders with every line received by the promised date.","type":"DeepSee","baseObject":"PurchaseOrder","deepseeKpiSpec":{"namespace":"SC","cube":"RushSupplier","kpiMeasure":"%COUNT","valueType":"percentage","kpiConditions":["[Outcome].[H1].[Outcome].&[On time in full]"],"kpiDimensions":[{"name":"supplier","label":"Supplier","cubeDimension":"[Supplier].[H1].[Supplier]"},{"name":"day","label":"Operations day","cubeDimension":"[Day].[H1].[Day]"}]}}
        set weather={"name":"RushOutdoorHumidity","label":"Peak outdoor relative humidity (%)","description":"Maximum observed outdoor relative humidity within the selected time range.","type":"DeepSee","baseObject":"Location","deepseeKpiSpec":{"namespace":"SC","cube":"RushWeather","kpiMeasure":"PeakHumidity","valueType":"raw","kpiDimensions":[{"name":"time","label":"Observation (UTC)","cubeDimension":"[Observed].[H1].[Time]"}]}}
        for i=1,2 {
            set spec=$select(i=1:supplier,1:weather)
            set obj=##class(SC.Core.Analytics.KPI.KpiDefinition).nameIDXOpen(spec.name)
            if '$isobject(obj) {set obj=##class(SC.Core.Analytics.KPI.KpiDefinition).%New()}
            $$$ThrowOnError(obj.%JSONImport(spec))
            $$$ThrowOnError(obj.%Save())
        }
        set sc=$$$OK
    } catch e {
        set sc=e.AsStatus()
    }
    quit sc
}
}
