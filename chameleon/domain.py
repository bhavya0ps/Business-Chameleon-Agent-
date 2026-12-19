"""Validated accounting schema. All stored money is integer minor currency units."""
from datetime import date
from decimal import Decimal,InvalidOperation
import hashlib
import re
from pydantic import BaseModel,Field,ConfigDict,model_validator

CURRENCIES=("INR","USD","EUR","GBP")
CATEGORIES=("IT","Logistics","Office","Marketing","Facilities","Professional Services","Other")
def key(text):return " ".join(text.casefold().split())
def minor(value):
    # Review UI expects an explicit decimal point, never locale guesses or float arithmetic.
    if not isinstance(value,str) or not re.fullmatch(r"-?\d{1,10}(?:\.\d{1,2})?",value.strip()):
        raise ValueError("Enter a plain amount like 1250.50 (no currency symbols or separators)")
    try:return int(Decimal(value.strip())*100)
    except InvalidOperation:raise ValueError("Invalid amount")
def money(value,currency):return f"{currency} {Decimal(value)/100:,.2f}"
def digest(data):return hashlib.sha256(data).hexdigest()

class Line(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    description:str=Field(min_length=1,max_length=120)
    category:str=Field(min_length=1,max_length=40)
    quantity:int=Field(ge=1,le=100000,strict=True)
    unit_minor:int=Field(ge=0,le=100000000000,strict=True)
    @model_validator(mode="after")
    def valid_category(self):
        if self.category not in CATEGORIES:raise ValueError("Unknown item category")
        if self.amount_minor>100000000000:raise ValueError("Line amount exceeds limit")
        return self
    @property
    def amount_minor(self):return self.quantity*self.unit_minor

class Invoice(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    supplier:str=Field(min_length=1,max_length=100)
    number:str=Field(min_length=1,max_length=60)
    issued:date
    due:date
    currency:str
    lines:list[Line]=Field(min_length=1,max_length=25)
    tax_minor:int=Field(ge=0,le=100000000000,strict=True)
    discount_minor:int=Field(ge=0,le=100000000000,strict=True)
    adjustment_minor:int=Field(ge=-100000000000,le=100000000000,strict=True)
    adjustment_reason:str=Field(default="",max_length=180)
    total_minor:int=Field(gt=0,le=100000000000,strict=True)
    paid_minor:int=Field(ge=0,le=100000000000,strict=True)
    source_sha256:str=Field(pattern=r"^[a-f0-9]{64}$")
    source_name:str=Field(min_length=1,max_length=180)
    source_page:int=Field(ge=1,le=12,strict=True)
    source_kind:str=Field(pattern="^(fixture|donut_reviewed|manual_reviewed)$")
    @model_validator(mode="after")
    def validate_totals(self):
        if self.currency not in CURRENCIES:raise ValueError("Unsupported reviewed currency")
        if self.due<self.issued:raise ValueError("Due date cannot precede issue date")
        if self.adjustment_minor and not self.adjustment_reason:raise ValueError("Nonzero adjustment needs a reason")
        if self.total_minor!=self.subtotal_minor+self.tax_minor-self.discount_minor+self.adjustment_minor:
            raise ValueError("Total must reconcile exactly: lines + tax - discount + adjustment")
        if self.paid_minor>self.total_minor:raise ValueError("Paid cannot exceed invoice total")
        return self
    @property
    def subtotal_minor(self):return sum(x.amount_minor for x in self.lines)
    @property
    def balance_minor(self):return self.total_minor-self.paid_minor
    @property
    def natural_key(self):return digest((key(self.supplier)+"\0"+key(self.number)).encode())
    @property
    def source_key(self):return f"{self.source_sha256}:{self.source_page}"
    @property
    def id(self):return "INV-"+self.natural_key[:16]
    def record(self):
        return {"id":self.id,"supplier":self.supplier,"number":self.number,
                "issued":self.issued.isoformat(),"due":self.due.isoformat(),"currency":self.currency,
                "total_minor":self.total_minor,"paid_minor":self.paid_minor,"balance_minor":self.balance_minor,
                "source_name":self.source_name,"source_page":self.source_page,"source_kind":self.source_kind}
