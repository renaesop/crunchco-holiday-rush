"""Translate the contest CSV headers to SCO's published writable property names."""
import argparse
import csv
from pathlib import Path

SOURCES = {
    "Location": ("locations", "ID:uid Name:name Type:type Status:status Street:street City:city State:stateProvince Country:country Zip:postalCode Coordinates:coordinates"),
    "Supplier": ("suppliers", "ID:uid Name:name Type:type Status:status PrimaryLocation:primaryLocationId"),
    "Product": ("products", "ID:uid Name:name Type:type Brand:productBrand Category:productCategory Family:productFamily"),
    "Carrier": ("carriers", "ID:uid Name:name Type:type Status:status"),
    "ProductInventory": ("productInventory", "id:uid LocationId:siteLocationId ProductId:productId Quantity:quantity UoM:quantityUom ExpirationDate:expirationDate"),
    "PurchaseOrder": ("purchaseOrders", "ID:uid SupplierId:supplierId Status:orderStatus PlacedDate:orderPlacedDate ShipTo:shipToLocationId OrderValue:orderValue ValueCurrency:orderCurrency RequestShipDate:requestedShipDate RequestedDeliveryDate:requestedDeliveryDate"),
    "PurchaseOrderLine": ("purchaseOrderLines", "ID:uid OrderId:purchaseOrderId lineNumber:lineNumber ProductId:productId Quantity:quantity UoM:unitOfMeasure Status:status Value:value Currency:valueCurrency"),
    "SupplyShipment": ("supplyShipments", "ID:uid SupplierId:supplierId Status:status CarrierID:carrierId OriginId:originLocationId DestinationId:destinationLocationId ShipDate:actualShipDate ETA:estimatedTimeOfArrival DeliveryDate:actualTimeOfArrival RequestedDeliveryDate:requestedTimeOfArrival CommittedDeliveryDate:committedTimeOfArrival"),
    "SupplyShipmentLine": ("supplyShipmentLines", "ID:uid ShipmentId:supplyShipmentId lineNumber:lineNumber OrderLineId:purchaseOrderLineId OrderId:purchaseOrderId OrderLineNumber:purchaseOrderLineNumber ProductId:productId Quantity:quantityShipped UoM:unitOfMeasure"),
}


def stage(source, destination):
    destination.mkdir(exist_ok=True, parents=True)
    for table, (stem, definition) in SOURCES.items():
        pairs = [item.split(":") for item in definition.split()]
        with (source / f"{stem}.csv").open(encoding="utf-8-sig", newline="") as incoming:
            rows = csv.DictReader(incoming)
            missing = set(key for key, _ in pairs) - set(rows.fieldnames or [])
            if missing:
                raise ValueError(f"{stem}: missing {sorted(missing)}")
            with (destination / f"{table}.csv").open("w", encoding="utf-8", newline="") as outgoing:
                out = csv.writer(outgoing, lineterminator="\n")
                out.writerow([column for _, column in pairs])
                for row in rows:
                    out.writerow([row[key] for key, _ in pairs])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    stage(args.source, args.destination)
