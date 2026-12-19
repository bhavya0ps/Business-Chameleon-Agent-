"""Deterministic, exact-minor-unit finance/operations tools; no model arithmetic."""
from collections import defaultdict
from datetime import date
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field,model_validator
from .domain import CURRENCIES,key,money

class Scope(BaseModel):
    model_config=ConfigDict(extra="forbid")
    currency:Literal["INR","USD","EUR","GBP"]="INR"
    start:date|None=None
    end:date|None=None
    as_of:date=date(2025,12,15)
    @model_validator(mode="after")
    def dates(self):
        if self.start and self.end and self.start>self.end:raise ValueError("Start date must not be after end date")
        return self

PERSONAS={
 "Finance": ["overview","overdue_payables","supplier_spend","invoice_lookup"],
 "Procurement":["supplier_spend","supplier_profile","category_spend","invoice_lookup"],
 "Operations":["overview","category_spend","supplier_profile","invoice_lookup"],
 "Risk":["risk_flags","overdue_payables","supplier_spend","invoice_lookup"],
}
DESCRIPTIONS={
 "overview":"Summarize total invoiced, paid, outstanding and invoice count within selected currency/date scope.",
 "overdue_payables":"List unpaid or partially paid invoices with due date strictly before selected as_of date.",
 "supplier_spend":"Rank suppliers by gross invoice total in selected currency/date scope.",
 "supplier_profile":"Find exact normalized supplier name and show invoice relationships and totals.",
 "category_spend":"Rank line-item spend by category, excluding invoice-level taxes, discounts and adjustments.",
 "invoice_lookup":"Find exact invoice number in selected currency/date scope.",
 "risk_flags":"Show deterministic screening flags: invoice balance overdue and top supplier concentration above 50%; not a fraud judgment."
}
class EmptyArgs(BaseModel):
    model_config=ConfigDict(extra="forbid")
class SupplierArgs(EmptyArgs):
    supplier:str=Field(min_length=1,max_length=100)
class LookupArgs(EmptyArgs):
    number:str=Field(min_length=1,max_length=60)
ARG_TYPES={**{x:EmptyArgs for x in DESCRIPTIONS},"supplier_profile":SupplierArgs,"invoice_lookup":LookupArgs}

class Analytics:
    def __init__(self,invoices,scope):
        self.scope=scope
        self.rows=[i for i in invoices if i.currency==scope.currency and
            (scope.start is None or i.issued>=scope.start) and (scope.end is None or i.issued<=scope.end) and i.issued<=scope.as_of]
    def result(self,tool,summary,rows):
        return {"tool":tool,"scope":self.scope.model_dump(mode="json"),"summary":summary,
                "matched_count":len(rows),"records":[i.record() for i in rows[:15]],
                "source_ids":[i.id for i in rows],"records_truncated":len(rows)>15}
    def overview(self):
        rows=self.rows;c=self.scope.currency
        return self.result("overview",{"invoice_count":len(rows),"invoiced_minor":sum(i.total_minor for i in rows),
            "paid_minor":sum(i.paid_minor for i in rows),"outstanding_minor":sum(i.balance_minor for i in rows),
            "invoiced":money(sum(i.total_minor for i in rows),c),"paid":money(sum(i.paid_minor for i in rows),c),
            "outstanding":money(sum(i.balance_minor for i in rows),c)},rows)
    def overdue_payables(self):
        rows=sorted([i for i in self.rows if i.balance_minor>0 and i.due<self.scope.as_of],key=lambda i:(i.due,i.id))
        return self.result("overdue_payables",{"as_of":self.scope.as_of.isoformat(),"overdue_count":len(rows),
            "overdue_minor":sum(i.balance_minor for i in rows),"overdue_balance":money(sum(i.balance_minor for i in rows),self.scope.currency)},rows)
    def supplier_spend(self):
        groups=defaultdict(lambda:{"supplier":"","total_minor":0,"invoices":0})
        for i in self.rows:
            g=groups[key(i.supplier)];g["supplier"]=i.supplier;g["total_minor"]+=i.total_minor;g["invoices"]+=1
        ranked=sorted(groups.values(),key=lambda x:(-x["total_minor"],x["supplier"]))
        return self.result("supplier_spend",{"supplier_count":len(ranked),"top_suppliers":[{**g,"spend":money(g["total_minor"],self.scope.currency)} for g in ranked[:10]]},self.rows)
    def supplier_profile(self,supplier):
        rows=[i for i in self.rows if key(i.supplier)==key(supplier)]
        categories=sorted({l.category for i in rows for l in i.lines})
        items=sorted({l.description for i in rows for l in i.lines})
        return self.result("supplier_profile",{"supplier":supplier,"invoice_count":len(rows),"categories":categories,"products":items[:12],
            "spend":money(sum(i.total_minor for i in rows),self.scope.currency),
            "balance":money(sum(i.balance_minor for i in rows),self.scope.currency)},rows)
    def category_spend(self):
        g=defaultdict(int)
        for i in self.rows:
            for l in i.lines:g[l.category]+=l.amount_minor
        ranked=sorted(g.items(),key=lambda x:(-x[1],x[0]))
        return self.result("category_spend",{"basis":"line items before invoice-level taxes, discount and adjustment",
            "categories":[{"category":c,"line_minor":n,"line_spend":money(n,self.scope.currency)} for c,n in ranked]},self.rows)
    def invoice_lookup(self,number):
        rows=[i for i in self.rows if key(i.number)==key(number)]
        return self.result("invoice_lookup",{"number":number,"matched":len(rows),"invoices":[i.record() for i in rows[:5]]},rows)
    def risk_flags(self):
        spend=self.supplier_spend()["summary"]["top_suppliers"]
        total=sum(i.total_minor for i in self.rows)
        overdue=self.overdue_payables()
        flags=[]
        if spend and total and spend[0]["total_minor"]*2>total:
            flags.append({"type":"supplier_concentration","supplier":spend[0]["supplier"],"share_percent":round(spend[0]["total_minor"]*100/total,2),"threshold_percent":50})
        if overdue["matched_count"]:flags.append({"type":"overdue_balance","count":overdue["matched_count"],"balance":overdue["summary"]["overdue_balance"]})
        return self.result("risk_flags",{"flags":flags,"note":"Rule-based screening only, not fraud detection; no currency conversion."},self.rows)

    def invoke(self,tool,args):
        if tool not in ARG_TYPES:raise ValueError("Unknown tool")
        validated=ARG_TYPES[tool].model_validate(args)
        return getattr(self,tool)(**validated.model_dump())
