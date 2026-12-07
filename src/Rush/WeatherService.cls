Class Rush.WeatherService Extends Ens.BusinessService
{
ClassMethod EnableInRunningProduction() As %Status
{
    try {
        $$$ThrowOnError(##class(Ens.Director).GetProductionStatus(.name,.state))
        if state'=1 { throw ##class(%Exception.General).%New("Start the SCO production first") }
        set production=##class(Ens.Config.Production).%OpenId(name)
        set item=production.FindItemByConfigName("Holiday Rush Weather")
        if '$isobject(item) {
            set item=##class(Ens.Config.Item).%New()
            set item.Name="Holiday Rush Weather",item.ClassName="Rush.WeatherService",item.Enabled=1,item.PoolSize=0
            do production.Items.Insert(item)
            $$$ThrowOnError(production.%Save())
        } elseif item.ClassName'="Rush.WeatherService" {
            throw ##class(%Exception.General).%New("The service name is already in use")
        }
        $$$ThrowOnError(##class(Ens.Director).UpdateProduction())
        set sc=$$$OK
    } catch e {
        set sc=e.AsStatus()
    }
    quit sc
}

ClassMethod Feed(json As %String) As %String
{
    $$$ThrowOnError(##class(Ens.Director).CreateBusinessService("Holiday Rush Weather",.service))
    set message=##class(Ens.StringRequest).%New()
    set message.StringValue=json
    $$$ThrowOnError(service.ProcessInput(message,.response))
    quit response.StringValue
}

/// A data integration service for UTC, whole-second warehouse observations.
/// Feed adapters can call the same transactional handler through the IRIS bridge.
Method OnProcessInput(request As Ens.StringRequest, Output response As Ens.StringResponse) As %Status
{
    try {
        set result=..Observe({}.%FromJSON(request.StringValue))
        set response=##class(Ens.StringResponse).%New()
        set response.StringValue=result.%ToJSON()
        set sc=$$$OK
    } catch e {
        set sc=e.AsStatus()
    }
    quit sc
}

ClassMethod Observe(data As %DynamicObject) As %DynamicObject
{
    set site=data.site,stamp=data.stamp,rh=data.humidity,source=data.source
    if site'="LOC-WARE-001" { throw ##class(%Exception.General).%New("Unknown warehouse") }
    if stamp'?4N1"-"2N1"-"2N1"T"2N1":"2N1":"2N1"Z" { throw ##class(%Exception.General).%New("Expected UTC timestamp") }
    set date=$zdatetimeh($translate($extract(stamp,1,19),"T"," "),3,1)
    if (data.%GetTypeOf("humidity")'="number")!(rh<0)!(rh>100)!(source="") { throw ##class(%Exception.General).%New("Invalid humidity or source") }
    lock +^RushWeatherLock(site):5
    if '$test { throw ##class(%Exception.General).%New("Warehouse update busy") }
    set previousLevel=$tlevel
    try {
        tstart
        set s=##class(Rush.WeatherStation).%OpenId(site)
        if '$isobject(s) { set s=##class(Rush.WeatherStation).%New(),s.Site=site }
        set action="unchanged"
        if (s.LastStamp="")!(stamp]s.LastStamp) {
            set reading=##class(Rush.WeatherReading).%New()
            set reading.Site=site,reading.Stamp=stamp,reading.Source=source,reading.Humidity=rh
            $$$ThrowOnError(reading.%Save())
            if (rh>=85)&&(s.ActiveIssue="") {
                set issue=##class(SC.Data.Issue).%New()
                set issue.uid=$system.Util.CreateGUID(),issue.source="Holiday Rush weather feed"
                set issue.status="open",issue.triggerType="externalEvent",issue.issueCategory="Storage humidity"
                set issue.impactedObjectType="Location",issue.impactedObjectId=site
                set issue.description="Outdoor RH "_rh_"% at "_stamp_". Check drafty bays and protect cookies and candy canes."
                set issue.severity=2,issue.urgency=2
                $$$ThrowOnError(issue.%Save())
                set s.ActiveIssue=issue.uid,action="opened"
            } elseif (rh<=75)&&(s.ActiveIssue'="") {
                set issue=##class(SC.Data.Issue).uidIndexOpen(s.ActiveIssue)
                if '$isobject(issue) { throw ##class(%Exception.General).%New("Linked issue is missing") }
                set issue.status="closed",issue.resolutionType="noLongerValid",issue.closeTime=$translate($extract(stamp,1,19),"T"," ")
                set issue.resolutionNote="Outdoor humidity fell to "_rh_"% at "_stamp_"."
                $$$ThrowOnError(issue.%Save())
                set s.ActiveIssue="",action="closed"
            }
            set s.LastStamp=stamp,s.Humidity=rh
            $$$ThrowOnError(s.%Save())
        } else {
            set action="ignored duplicate or older observation"
        }
        tcommit
        set result={},result.action=action,result.activeIssue=s.ActiveIssue,result.lastStamp=s.LastStamp
    } catch e {
        if $tlevel>previousLevel { trollback 1 }
        lock -^RushWeatherLock(site)
        throw e
    }
    lock -^RushWeatherLock(site)
    quit result
}
}
