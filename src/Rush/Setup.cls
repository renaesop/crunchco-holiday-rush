Class Rush.Setup Extends %RegisteredObject
{
ClassMethod Install(root As %String = "/tmp/holiday-rush") As %Status
{
    try {
        set py=##class(%SYS.Python).Import("runpy")
        do py."run_path"(root_"/scripts/load_iris.py")
        do py."run_path"(root_"/scripts/refresh_iris.py")
        $$$ThrowOnError(##class(Rush.StockFact).Refresh())
        $$$ThrowOnError(##class(Rush.Kpis).Install())
        $$$ThrowOnError(##class(Rush.WeatherService).EnableInRunningProduction())
        do py."run_path"(root_"/scripts/ingest_weather.py")
        $$$ThrowOnError(##class(%DeepSee.Utils).%BuildCube("RushSupplier"))
        $$$ThrowOnError(##class(%DeepSee.Utils).%BuildCube("RushWeather"))
        $$$ThrowOnError(##class(%DeepSee.Utils).%BuildCube("RushStock"))
        set sc=$$$OK
    } catch e {
        set sc=e.AsStatus()
    }
    quit sc
}
}
