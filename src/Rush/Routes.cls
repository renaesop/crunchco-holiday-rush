Class Rush.Routes Extends %CSP.REST
{
Parameter CHARSET = "utf-8";
XData UrlMap [ XMLNamespace = "http://www.intersystems.com/urlmap" ]
{
<Routes>
  <Route Url="/lots/:product" Method="GET" Call="GetLot"/>
</Routes>
}

ClassMethod GetLot(product As %String) As %Status
{
    set %response.ContentType="application/json"
    set site=$get(%request.Data("site",1),"LOC-WARE-001")
    set day=$get(%request.Data("asOf",1),"2026-12-11")
    set invalid=0
    try {
        if day'?4N1"-"2N1"-"2N { throw ##class(%Exception.General).%New("Invalid date") }
        set dayNumber=$zdateh(day,3)
        if $zdate(dayNumber,3)'=day { throw ##class(%Exception.General).%New("Invalid date") }
    } catch ex {
        set %response.Status="400 Bad Request"
        write {"error":"asOf must be a valid date in YYYY-MM-DD format"}.%ToJSON()
        set invalid=1
    }
    if invalid quit $$$OK
    try {
        set result=##class(Rush.Lots).Next(product,site,dayNumber)
        write result.%ToJSON()
    } catch ex {
        set %response.Status="500 Internal Server Error"
        write {"error":"Inventory query failed"}.%ToJSON()
    }
    quit $$$OK
}
}
