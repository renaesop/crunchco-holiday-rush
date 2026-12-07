Class Rush.OrderFact Extends %Persistent
{
Property SnapshotDay As %Date [ Required ];
Property OrderUid As %String(MAXLEN = 80) [ Required ];
Property Supplier As %String(MAXLEN = 80) [ Required ];
Property SupplierName As %String(MAXLEN = 120);
Property Outcome As %String(MAXLEN = 24) [ Required ];
Property Timely As %Integer(MINVAL = 0, MAXVAL = 1) [ Required ];
Index OrderSnapshot On (SnapshotDay, OrderUid) [ IdKey ];
}
