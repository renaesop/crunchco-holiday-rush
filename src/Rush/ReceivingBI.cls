/// Read-only bridge for the local Streamlit review. The browser supplies no query text.
Class Rush.ReceivingBI Extends %RegisteredObject
{

/// Run the dashboard pivots, stock detail and supplier drill-down.
ClassMethod Read() As %DynamicObject
{
    set data={}
    for name="Supplier reliability","Order outcomes","Outdoor humidity","Shelf life","Packs by item" {
        set path="Holiday Rush/"_name_".pivot"
        set mdx=##class(%DeepSee.Utils).%GetMDXFromPivot(path,.sc,1,,.rs)
        $$$ThrowOnError(sc)
        do data.%Set(name,..Rows(rs,1))
    }
    set mdx="SELECT [Measures].[%COUNT] ON 0, NON EMPTY CROSSJOIN([Vendor].[H1].[Name].Members,[Outcome].[H1].[Outcome].Members) ON 1 FROM [RushSupplier]"
    set rs=##class(%DeepSee.ResultSet).%New()
    $$$ThrowOnError(rs.%PrepareMDX(mdx))
    $$$ThrowOnError(rs.%Execute())
    // IRIS numbers tuple members from the innermost dimension out.
    do data.%Set("Outcome by supplier",..Rows(rs,2))
    set days=$system.SQL.Execute("SELECT DISTINCT %ODBCOUT(SnapshotDay) FROM Rush.OrderFact")
    if (days.%SQLCODE<0) { throw ##class(%Exception.General).%New("Cannot read snapshot") }
    if 'days.%Next() { throw ##class(%Exception.General).%New("No orders") }
    set data.asOf=days.%GetData(1)
    if days.%Next() { throw ##class(%Exception.General).%New("Multiple order snapshots in SC") }
    quit data
}

ClassMethod Rows(rs As %DeepSee.ResultSet, levels As %Integer) As %DynamicArray [ Private ]
{
    set rows=[]
    for i=1:1:rs.%GetRowCount() {
        kill label
        do rs.%GetOrdinalLabel(.label,2,i)
        set row=[]
        for j=levels:-1:1 { do row.%Push(label(j),"string") }
        for j=1:1:rs.%GetColumnCount() {
            do row.%Push(rs.%GetOrdinalValue(j,i),"number")
        }
        do rows.%Push(row)
    }
    quit rows
}

ClassMethod Print()
{
    try {
        set data=..Read()
        write !,"RUSH-BI:",data.%ToJSON(),!
    } catch ex {
        do $system.Status.DisplayError(ex.AsStatus())
        halt
    }
}

}
