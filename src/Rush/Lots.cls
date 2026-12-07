Class Rush.Lots Extends %RegisteredObject
{

/// The snapshot is the competition's 11 December operations day. A lot expiring
/// on the 21st day is still inside the exclusion window; day 22 is safe.
ClassMethod Next(product As %String, site As %String = "LOC-WARE-001", day As %Date) As %DynamicObject
{
    set firstSafe=$zdate(day+22,3)_" 00:00:00"
    set stmt=##class(%SQL.Statement).%New()
    set query="SELECT TOP 1 uid AS lot, productId AS product, siteLocationId AS site, quantity AS qty, expirationDate AS expires FROM SC_Data.ProductInventory WHERE productId=? AND siteLocationId=? AND quantity>0 AND expirationDate>=CAST(? AS TIMESTAMP) ORDER BY expirationDate, uid"
    set sc=stmt.%Prepare(query)
    if $$$ISERR(sc) { throw ##class(%Exception.StatusException).CreateFromStatus(sc) }
    set rows=stmt.%Execute(product,site,firstSafe)
    if rows.%SQLCODE<0 { throw ##class(%Exception.General).%New(rows.%Message) }
    set reply={}
    do reply.%Set("product",product)
    do reply.%Set("site",site)
    do reply.%Set("asOf",$zdate(day,3))
    do reply.%Set("excludeThrough",$zdate(day+21,3))
    if rows.%Next() {
        set lot={}
        do lot.%Set("id",rows.%Get("lot"))
        do lot.%Set("quantity",rows.%Get("qty"),"number")
        do lot.%Set("expires",rows.%Get("expires"))
        do reply.%Set("lot",lot)
    } else {
        do reply.%Set("lot","","null")
    }
    quit reply
}
}
