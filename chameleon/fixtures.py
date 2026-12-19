"""Original fictional invoice dataset, deterministic; no real companies or data."""
from .domain import Invoice,Line,digest
from datetime import date

def sample_invoices():
    base=[
      ("Aster Networks","AN-251","2025-09-03","2025-10-03","INR",[("Network switches","IT",5,480000)],432000,0,0),
      ("Aster Networks","AN-274","2025-10-05","2025-11-04","INR",[("Support subscription","IT",1,1200000)],216000,0,1416000),
      ("Blue Harbor Logistics","BH-106","2025-10-15","2025-11-14","INR",[("Freight shipment","Logistics",3,350000)],189000,0,500000),
      ("Orchid Office Supply","OO-128","2025-11-04","2025-12-04","INR",[("Desk chairs","Office",8,220000)],316800,0,0),
      ("Cloudfern Studio","CS-910","2025-11-10","2025-12-10","INR",[("Campaign assets","Marketing",1,950000)],171000,50000,1000000),
      ("Blue Harbor Logistics","BH-110","2025-11-20","2025-12-20","INR",[("Delivery service","Logistics",4,140000)],100800,0,0),
      ("Atlas Components","AC-07","2025-11-22","2025-12-22","USD",[("Device modules","IT",12,4500)],0,0,0),
      ("Horizon Facilities","HF-45","2025-12-02","2026-01-01","INR",[("Maintenance","Facilities",2,260000)],93600,0,0),
      ("Orchid Office Supply","OO-139","2025-12-02","2026-01-01","INR",[("Paper cartons","Office",10,32000)],57600,0,377600),
      ("Atlas Components","AC-09","2025-12-05","2026-01-04","USD",[("Sensor bracket","IT",30,1700)],0,0,20000),
    ]
    result=[]
    for sup,num,issued,due,curr,items,tax,discount,paid in base:
        lines=[Line(description=x,category=c,quantity=q,unit_minor=u) for x,c,q,u in items]
        total=sum(l.amount_minor for l in lines)+tax-discount
        result.append(Invoice(supplier=sup,number=num,issued=date.fromisoformat(issued),due=date.fromisoformat(due),currency=curr,
            lines=lines,tax_minor=tax,discount_minor=discount,adjustment_minor=0,total_minor=total,paid_minor=paid,
            source_sha256=digest(("synthetic:"+num).encode()),source_name=num+"-fixture.json",source_page=1,source_kind="fixture"))
    return result
