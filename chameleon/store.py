"""Receipt graph persistence. Fixed Cypher templates only; no generated Cypher."""
import sqlite3
from pathlib import Path
import threading
from .domain import Invoice,key

class DuplicateInvoice(ValueError):pass
class SQLiteStore:
    """Clearly labelled fixture/standalone fallback; not Neo4j."""
    def __init__(self,path):
        if path!=":memory:":Path(path).parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path,check_same_thread=False)
        self.lock=threading.RLock()
        self.db.executescript("""
          CREATE TABLE IF NOT EXISTS invoice(id TEXT PRIMARY KEY,natural_key TEXT UNIQUE NOT NULL,source_key TEXT UNIQUE NOT NULL,data_json TEXT NOT NULL);
          CREATE TABLE IF NOT EXISTS metadata(k TEXT PRIMARY KEY,v TEXT NOT NULL);
        """)
    def seeded(self):
        with self.lock:return bool(self.db.execute("SELECT 1 FROM metadata WHERE k='seeded'").fetchone())
    def mark_seeded(self):
        with self.lock,self.db:self.db.execute("INSERT OR IGNORE INTO metadata VALUES ('seeded','1')")
    def insert(self,invoice):
        try:
            with self.lock,self.db:self.db.execute("INSERT INTO invoice VALUES (?,?,?,?)",(invoice.id,invoice.natural_key,invoice.source_key,invoice.model_dump_json()))
        except sqlite3.IntegrityError:raise DuplicateInvoice("Duplicate supplier/invoice number or source page; no changes made")
    def all(self):
        with self.lock:return [Invoice.model_validate_json(row[0]) for row in self.db.execute("SELECT data_json FROM invoice ORDER BY id")]
    def graph(self,limit=15):
        invoices=self.all()[:limit]
        return projected_edges(invoices)
    def close(self):self.db.close()

def projected_edges(invoices):
    nodes={};edges=[]
    def put(id,label,kind):nodes[id]={"id":id,"label":label,"kind":kind}
    for i in invoices:
        sup="sup:"+key(i.supplier);put(sup,i.supplier,"Supplier");put(i.id,i.number,"Invoice")
        src="src:"+i.source_sha256;put(src,i.source_name,"SourceDocument")
        edges+=[{"from":sup,"to":i.id,"label":"ISSUED"},{"from":i.id,"to":src,"label":"FROM_SOURCE"}]
        for n,l in enumerate(i.lines):
            line=i.id+":"+str(n);put(line,l.description,"LineItem")
            cat="cat:"+l.category;put(cat,l.category,"Category")
            product="product:"+key(l.description);put(product,l.description,"Product")
            edges.extend([{"from":i.id,"to":line,"label":"CONTAINS"},{"from":line,"to":product,"label":"OF_PRODUCT"},{"from":line,"to":cat,"label":"IN_CATEGORY"}])
    return {"nodes":list(nodes.values()),"edges":edges}

CONSTRAINTS=[
    "CREATE CONSTRAINT invoice_id IF NOT EXISTS FOR (n:Invoice) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT invoice_natural IF NOT EXISTS FOR (n:Invoice) REQUIRE n.natural_key IS UNIQUE",
    "CREATE CONSTRAINT invoice_source IF NOT EXISTS FOR (n:Invoice) REQUIRE n.source_key IS UNIQUE",
    "CREATE CONSTRAINT supplier_key IF NOT EXISTS FOR (n:Supplier) REQUIRE n.key IS UNIQUE",
    "CREATE CONSTRAINT source_hash IF NOT EXISTS FOR (n:SourceDocument) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT line_id IF NOT EXISTS FOR (n:LineItem) REQUIRE n.id IS UNIQUE",
    "CREATE CONSTRAINT product_key IF NOT EXISTS FOR (n:Product) REQUIRE n.key IS UNIQUE",
    "CREATE CONSTRAINT category_name IF NOT EXISTS FOR (n:Category) REQUIRE n.name IS UNIQUE",
    "CREATE CONSTRAINT meta_key IF NOT EXISTS FOR (n:WorkspaceMeta) REQUIRE n.key IS UNIQUE",
]
INSERT="""
MERGE (s:Supplier {key:$supplier_key}) ON CREATE SET s.name=$supplier
MERGE (d:SourceDocument {id:$hash}) ON CREATE SET d.name=$filename
CREATE (i:Invoice {id:$id,natural_key:$natural_key,source_key:$source_key,number:$number,
                   currency:$currency,total_minor:$total,paid_minor:$paid,issued:$issued,due:$due,
                   source_page:$page,data_json:$data_json})
CREATE (s)-[:ISSUED]->(i)
CREATE (i)-[:FROM_SOURCE]->(d)
WITH i
UNWIND $lines AS line
CREATE (l:LineItem {id:line.id,description:line.description,quantity:line.quantity,amount_minor:line.amount_minor})
CREATE (i)-[:CONTAINS]->(l)
MERGE (p:Product {key:line.product_key}) ON CREATE SET p.name=line.description
MERGE (l)-[:OF_PRODUCT]->(p)
MERGE (c:Category {name:line.category})
MERGE (l)-[:IN_CATEGORY]->(c)
RETURN count(l) AS line_count
"""
class Neo4jStore:
    def __init__(self,uri,password):
        from neo4j import GraphDatabase
        self.driver=GraphDatabase.driver(uri,auth=("neo4j",password),connection_timeout=5,max_transaction_retry_time=5)
        self.driver.verify_connectivity()
        for q in CONSTRAINTS:self.driver.execute_query(q,database_="neo4j")
    def query(self,q,params=None):
        records,_,_=self.driver.execute_query(q,parameters_=params or {},database_="neo4j")
        return [r.data() for r in records]
    def seeded(self):return bool(self.query("MATCH (m:WorkspaceMeta {key:'seeded'}) RETURN m.key AS key"))
    def mark_seeded(self):self.query("MERGE (:WorkspaceMeta {key:'seeded'})")
    def insert(self,i):
        from neo4j.exceptions import ConstraintError
        params={"id":i.id,"natural_key":i.natural_key,"source_key":i.source_key,"supplier_key":key(i.supplier),
                "supplier":i.supplier,"hash":i.source_sha256,"filename":i.source_name,"number":i.number,
                "currency":i.currency,"total":i.total_minor,"paid":i.paid_minor,"issued":i.issued.isoformat(),
                "due":i.due.isoformat(),"page":i.source_page,"data_json":i.model_dump_json(),
                "lines":[{"id":i.id+":"+str(n),"description":l.description,"quantity":l.quantity,
                          "amount_minor":l.amount_minor,"product_key":key(l.description),"category":l.category}
                         for n,l in enumerate(i.lines)]}
        try:self.query(INSERT,params)
        except ConstraintError:raise DuplicateInvoice("Duplicate supplier/invoice number or source page; no changes made")
    def all(self):
        rows=self.query("MATCH (:Supplier)-[:ISSUED]->(i:Invoice) RETURN i.data_json AS data_json ORDER BY i.id LIMIT 2000")
        return [Invoice.model_validate_json(x["data_json"]) for x in rows]
    def graph(self,limit=15):
        # Actual graph traversal; stable business identifiers, no model-authored Cypher.
        rows=self.query("""MATCH (s:Supplier)-[:ISSUED]->(i:Invoice)
          WITH s,i ORDER BY i.id LIMIT $limit
          MATCH (i)-[:FROM_SOURCE]->(d:SourceDocument)
          MATCH (i)-[:CONTAINS]->(l:LineItem)-[:OF_PRODUCT]->(p:Product)
          MATCH (l)-[:IN_CATEGORY]->(c:Category)
          RETURN s.key AS supplier_key,s.name AS supplier,i.id AS invoice,i.number AS number,
                 d.id AS source_id,d.name AS source_name,l.id AS line,l.description AS line_name,
                 p.key AS product_key,p.name AS product,c.name AS category LIMIT 400""",{"limit":limit})
        nodes={};edges=set()
        for r in rows:
            ids=[("sup:"+r["supplier_key"],r["supplier"],"Supplier"),(r["invoice"],r["number"],"Invoice"),
                 ("src:"+r["source_id"],r["source_name"],"SourceDocument"),(r["line"],r["line_name"],"LineItem"),
                 ("product:"+r["product_key"],r["product"],"Product"),("cat:"+r["category"],r["category"],"Category")]
            for id,label,kind in ids:nodes[id]={"id":id,"label":label,"kind":kind}
            for a,b,label in [(0,1,"ISSUED"),(1,2,"FROM_SOURCE"),(1,3,"CONTAINS"),(3,4,"OF_PRODUCT"),(3,5,"IN_CATEGORY")]:
                edges.add((ids[a][0],ids[b][0],label))
        return {"nodes":list(nodes.values()),"edges":[{"from":a,"to":b,"label":l} for a,b,l in sorted(edges)]}
    def close(self):self.driver.close()

def build_store(s):
    store=SQLiteStore(s.db_path) if s.mode=="demo" else Neo4jStore(s.neo4j_uri,s.neo4j_password)
    if s.seed and not store.seeded():
        from .fixtures import sample_invoices
        for i in sample_invoices():
            try:store.insert(i)
            except DuplicateInvoice:pass
        store.mark_seeded()
    return store
