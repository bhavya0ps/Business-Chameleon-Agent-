import json
import tempfile
import unittest
from datetime import date
from pathlib import Path
from io import BytesIO
from chameleon.domain import Invoice,Line,minor,money,digest
from chameleon.config import Settings
from chameleon.store import build_store,SQLiteStore,DuplicateInvoice,projected_edges,INSERT
from chameleon.fixtures import sample_invoices
from chameleon.analytics import Analytics,Scope
from chameleon.agent import Agent,parse_step
from chameleon.ocr import suggestions,open_page

class Scripted:
    def __init__(self,steps):self.steps=iter(steps)
    def next(self,*args):return next(self.steps)

class DomainTests(unittest.TestCase):
    def test_money(self):
        self.assertEqual(minor("1250.50"),125050)
        self.assertEqual(minor("-0.50"),-50)
        self.assertEqual(money(125050,"INR"),"INR 1,250.50")
        for value in ["1,250.50","12.345","1e3","₹12",12.0,""]:
            with self.assertRaises(ValueError):minor(value)
    def test_fixture_reconciles(self):
        for i in sample_invoices():
            self.assertEqual(i.total_minor,i.subtotal_minor+i.tax_minor-i.discount_minor+i.adjustment_minor)
            self.assertEqual(i.balance_minor,i.total_minor-i.paid_minor)
    def test_reject_mismatch(self):
        raw=sample_invoices()[0].model_dump();raw["total_minor"]+=1
        with self.assertRaises(ValueError):Invoice.model_validate(raw)
    def test_adjustment_needs_reason(self):
        raw=sample_invoices()[0].model_dump();raw["total_minor"]+=1;raw["adjustment_minor"]=1
        with self.assertRaises(ValueError):Invoice.model_validate(raw)
    def test_date_and_overpayment(self):
        raw=sample_invoices()[0].model_dump()
        for changes in [{"due":date(2000,1,1)},{"paid_minor":raw["total_minor"]+1}]:
            with self.assertRaises(ValueError):Invoice.model_validate({**raw,**changes})
    def test_currency_and_quantity(self):
        raw=sample_invoices()[0].model_dump()
        with self.assertRaises(ValueError):Invoice.model_validate({**raw,"currency":"BTC"})
        with self.assertRaises(ValueError):Line(description="Widget",category="IT",quantity=1.5,unit_minor=100)

class StoreTests(unittest.TestCase):
    def test_duplicates(self):
        s=SQLiteStore(":memory:")
        i=sample_invoices()[0]
        try:
            s.insert(i)
            with self.assertRaises(DuplicateInvoice):s.insert(i)
            # Same invoice number with different source still rejected.
            with self.assertRaises(DuplicateInvoice):s.insert(Invoice.model_validate({**i.model_dump(),"source_sha256":digest(b"new")}))
            # Same input source page with different number still rejected.
            with self.assertRaises(DuplicateInvoice):s.insert(Invoice.model_validate({**i.model_dump(),"number":"x-new"}))
            self.assertEqual(len(s.all()),1)
        finally:s.close()
    def test_persistence(self):
        with tempfile.TemporaryDirectory() as td:
            cfg=Settings(mode="demo",db_path=str(Path(td)/"db.sqlite3"))
            s=build_store(cfg);self.assertEqual(len(s.all()),10);s.close()
            s=build_store(cfg)
            try:self.assertEqual(len(s.all()),10)
            finally:s.close()
    def test_graph_relationships(self):
        g=projected_edges(sample_invoices()[:2])
        self.assertEqual(len([x for x in g["nodes"] if x["kind"]=="Supplier"]),1)
        self.assertEqual(len([x for x in g["nodes"] if x["kind"]=="Invoice"]),2)
        self.assertTrue({"ISSUED","FROM_SOURCE","CONTAINS","OF_PRODUCT","IN_CATEGORY"}<={x["label"] for x in g["edges"]})
    def test_fixed_cypher_template(self):
        self.assertIn("$supplier",INSERT);self.assertIn("$data_json",INSERT);self.assertIn("UNWIND $lines",INSERT)
        self.assertNotIn("Aster Networks",INSERT)

class AnalyticsTests(unittest.TestCase):
    def setUp(self):self.invoices=sample_invoices();self.a=Analytics(self.invoices,Scope())
    def test_currency_separation(self):
        inr=self.a.overview()["summary"];usd=Analytics(self.invoices,Scope(currency="USD")).overview()["summary"]
        self.assertEqual(inr["invoice_count"],8);self.assertEqual(usd["invoice_count"],2)
        self.assertEqual(usd["invoiced_minor"],105000)
        self.assertEqual(inr["invoiced_minor"],sum(i.total_minor for i in self.invoices if i.currency=="INR"))
    def test_overdue_strict_and_partial(self):
        result=self.a.overdue_payables()
        matched=[i for i in self.invoices if i.currency=="INR" and i.due<date(2025,12,15) and i.balance_minor>0]
        self.assertEqual(result["summary"]["overdue_minor"],sum(i.balance_minor for i in matched))
        self.assertNotIn("AN-274",[r["number"] for r in result["records"]])
        self.assertIn("BH-106",[r["number"] for r in result["records"]])
    def test_category_basis(self):
        r=self.a.category_spend()["summary"]
        self.assertEqual(sum(x["line_minor"] for x in r["categories"]),sum(i.subtotal_minor for i in self.a.rows))
    def test_lookup(self):
        r=self.a.invoice_lookup("AN-251")
        self.assertEqual(r["matched_count"],1)
        self.assertEqual(r["records"][0]["number"],"AN-251")
    def test_untrusted_lookup(self):
        self.assertEqual(self.a.invoice_lookup("MATCH (n) DELETE n")["matched_count"],0)
    def test_date_scope(self):
        a=Analytics(self.invoices,Scope(start=date(2025,12,1),as_of=date(2025,12,3)))
        self.assertEqual(a.overview()["summary"]["invoice_count"],2)
    def test_invalid_dates(self):
        with self.assertRaises(ValueError):Scope(start=date(2025,12,3),end=date(2025,12,1))

class AgentTests(unittest.TestCase):
    def setUp(self):self.s=Settings(mode="demo",db_path=":memory:");self.i=sample_invoices()
    def run_steps(self,steps,persona="Finance"):
        return Agent(self.s,Scripted(steps)).run("Test business question",persona,Scope(),self.i)
    def test_multi_tool_trace(self):
        r=self.run_steps(['{"tool":"overview","args":{}}','{"tool":"overdue_payables","args":{}}','{"final":"Summary [E1]. Overdue evidence [E2]."}'])
        self.assertEqual(r["status"],"answered");self.assertEqual(len(r["evidence"]),2)
        self.assertEqual(len(r["trace"]),3)
    def test_disallowed_tool(self):
        r=self.run_steps(['{"tool":"delete_invoice","args":{}}','{"tool":"category_spend","args":{}}',
                          '{"tool":"overview","args":{}}','{"final":"Evidence [E1]."}'])
        self.assertEqual([x["status"] for x in r["trace"][:2]],["denied_tool","denied_tool"])
        self.assertEqual(len(r["evidence"]),1)
    def test_fake_citation_rejected(self):
        r=self.run_steps(['{"tool":"overview","args":{}}','{"final":"Fabricated [E99]"}','{"final":"Valid [E1]"}'])
        self.assertEqual(r["trace"][1]["status"],"invalid_citations");self.assertEqual(r["status"],"answered")
    def test_no_evidence_final_rejected(self):
        r=self.run_steps(['{"final":"Answer [E1]"}']*self.s.max_steps)
        self.assertEqual(r["status"],"step_limit")
    def test_duplicate_tool_rejected(self):
        r=self.run_steps(['{"tool":"overview","args":{}}','{"tool":"overview","args":{}}','{"final":"Evidence [E1]"}'])
        self.assertEqual(r["trace"][1]["status"],"tool_rejected")
    def test_extra_args_rejected(self):
        r=self.run_steps(['{"tool":"overview","args":{"cypher":"MATCH (n) DELETE n"}}','{"tool":"overview","args":{}}','{"final":"Evidence [E1]"}'])
        self.assertEqual(r["trace"][0]["status"],"tool_rejected")
    def test_invalid_json(self):
        with self.assertRaises(ValueError):parse_step('not JSON')
    def test_model_failure_reported(self):
        r=self.run_steps([])
        self.assertEqual(r["status"],"model_error")
    def test_demo_personas(self):
        for p in ("Finance","Procurement","Operations","Risk"):
            r=Agent(self.s).run("Show supplier spend and overdue risk",p,Scope(),self.i)
            self.assertEqual(r["status"],"answered")
            self.assertTrue(r["evidence"])
    def test_lookup_demo(self):
        r=Agent(self.s).run("Find invoice AN-251","Finance",Scope(),self.i)
        self.assertEqual(r["evidence"][0]["tool"],"invoice_lookup")
    def test_public_mode_only_fixture(self):
        with self.assertRaises(ValueError):Settings(mode="full",public_fixture=True).validate()
        with self.assertRaises(ValueError):Settings(mode="demo",public_fixture=True,db_path="private.sqlite3").validate()

class OCRTests(unittest.TestCase):
    def test_raw_suggestions_no_culture_guess(self):
        r=suggestions({"menu":{"nm":"Notebook","cnt":"2 x","unitprice":"1,000"},"total":{"total_price":"2,000"}})
        self.assertEqual(r["lines"][0]["unit_price_raw"],"1,000")
        self.assertEqual(r["total_raw"],"2,000")
    def test_image_read(self):
        from PIL import Image
        b=BytesIO();Image.new("RGB",(120,80),"white").save(b,format="PNG")
        img=open_page("test.png",b.getvalue())
        self.assertEqual(img.size,(120,80))
    def test_pdf_raster(self):
        import fitz
        with fitz.open() as doc:
            page=doc.new_page();page.insert_text((20,30),"Synthetic receipt")
            data=doc.tobytes()
        img=open_page("test.pdf",data,1);self.assertGreater(img.width,0)
        with self.assertRaises(ValueError):open_page("test.pdf",data,2)
    def test_invalid_type(self):
        with self.assertRaises(ValueError):open_page("unsafe.exe",b"binary")
if __name__=="__main__":unittest.main()
