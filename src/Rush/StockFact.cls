/// Current warehouse snapshot only. Replacing this derived table never mutates SCO lots.
Class Rush.StockFact Extends %Persistent
{
Property LotUid As %String(MAXLEN = 80) [ Required ];
Property Component As %String(MAXLEN = 80) [ Required ];
Property ShelfBand As %String(MAXLEN = 40) [ Required ];
Property Packs As %Integer(MINVAL = 1) [ Required ];
Property PctOfStock As %Numeric(SCALE = 9) [ Required ];
Index ByLot On LotUid [ Unique ];

/// Same midnight cutoff as Rush.Lots.Next. The contest's single site uses whole packs.
ClassMethod Refresh() As %Status
{
    set level=$tlevel
    try {
        tstart
        set days=$system.SQL.Execute("SELECT DISTINCT %ODBCOUT(SnapshotDay) FROM Rush.OrderFact")
        if 'days.%Next() { throw ##class(%Exception.General).%New("Missing order snapshot") }
        set day=$zdateh(days.%GetData(1),3)
        if days.%Next() { throw ##class(%Exception.General).%New("Multiple order snapshots") }
        set sql="SELECT uid,productId,quantity,quantityUom,%ODBCOUT(expirationDate) FROM SC_Data.ProductInventory WHERE siteLocationId=? AND quantity>0"
        set rows=##class(%SQL.Statement).%ExecDirect(,sql,"LOC-WARE-001")
        if rows.%SQLCODE<0 { throw ##class(%Exception.General).%New(rows.%Message) }
        set total=0
        while rows.%Next() {
            set uid=rows.%GetData(1),qty=rows.%GetData(3),expiry=$extract(rows.%GetData(5),1,10)
            if (rows.%GetData(4)'="Each")!(qty\1'=qty)!(expiry="") {
                throw ##class(%Exception.General).%New("Check pack units and expiration for "_uid)
            }
            set remaining=$zdateh(expiry,3)-day
            set band=$select(remaining<0:"Expired",remaining<22:"Hold 0-21 days",1:"Ship 22+ days")
            set stock(uid)=$listbuild(rows.%GetData(2),band,qty),total=total+qty
        }
        if rows.%SQLCODE<0 { throw ##class(%Exception.General).%New(rows.%Message) }
        set cleared=$system.SQL.Execute("DELETE FROM Rush.StockFact")
        if cleared.%SQLCODE<0 { throw ##class(%Exception.General).%New(cleared.%Message) }
        set uid=""
        for {
            set uid=$order(stock(uid)) quit:uid=""
            set component=$listget(stock(uid),1),band=$listget(stock(uid),2),qty=$listget(stock(uid),3)
            set fact=..%New()
            set fact.LotUid=uid,fact.Component=component,fact.ShelfBand=band
            set fact.Packs=qty,fact.PctOfStock=100*qty/total
            $$$ThrowOnError(fact.%Save())
        }
        tcommit
        set sc=$$$OK
    } catch e {
        if $tlevel>level { trollback 1 }
        set sc=e.AsStatus()
    }
    quit sc
}
}
