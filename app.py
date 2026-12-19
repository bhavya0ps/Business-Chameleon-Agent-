"""Business Chameleon Agent — Streamlit workspace."""
from datetime import date
import hmac
import json
from pathlib import Path
import re
import threading
import time
import streamlit as st
import pandas as pd
from chameleon.config import Settings
from chameleon.store import build_store,DuplicateInvoice
from chameleon.analytics import Scope,Analytics,PERSONAS
from chameleon.agent import Agent
from chameleon.domain import Invoice,Line,CURRENCIES,CATEGORIES,minor,money,digest,key

st.set_page_config(page_title="Business Chameleon",page_icon="◇",layout="wide")

@st.cache_resource(show_spinner="Loading local knowledge workspace…")
def backend():
    s=Settings().validate(auth=True)
    return build_store(s),Agent(s),threading.RLock()

@st.cache_resource(show_spinner="Loading Donut on CPU…")
def donut():
    from chameleon.ocr import DonutOCR
    return DonutOCR(Settings().validate())

def authenticate(s):
    if s.public_fixture:return "viewer"
    if st.session_state.get("role") in ("owner","viewer"):return st.session_state.role
    st.title("Business Chameleon")
    st.write("Private local business analysis workspace.")
    with st.form("sign_in"):
        password=st.text_input("Workspace passphrase",type="password")
        submit=st.form_submit_button("Sign in",type="primary")
    if submit:
        if hmac.compare_digest(password.encode(),s.owner_password.encode()):
            st.session_state.role="owner";st.rerun()
        elif hmac.compare_digest(password.encode(),s.viewer_password.encode()):
            st.session_state.role="viewer";st.rerun()
        else:
            # Strong random passwords; modest local delay is not a replacement for external auth.
            time.sleep(0.7);st.error("Invalid passphrase.")
    st.stop()

def scoped_table(invoices):
    rows=[i.record() for i in invoices]
    return pd.DataFrame([{"Invoice":r["number"],"Supplier":r["supplier"],"Issued":r["issued"],"Due":r["due"],
                          "Currency":r["currency"],"Total":money(r["total_minor"],r["currency"]),
                          "Outstanding":money(r["balance_minor"],r["currency"]),"Source":r["source_name"],
                          "Page":r["source_page"],"Type":r["source_kind"]} for r in rows])

def dot_graph(g):
    colors={"Supplier":"#DCEEE4","Invoice":"#FCEBC5","SourceDocument":"#E3EDFF","LineItem":"#F5F2ED","Product":"#DAE7F7","Category":"#D4E9D5"}
    q=lambda x:json.dumps(str(x),ensure_ascii=False)
    lines=['digraph G {','rankdir=LR; graph [bgcolor="transparent",splines=true]; node [shape=box,style="rounded,filled",fontname="Arial",fontsize=10,color="#A9BFB5"]; edge [color="#809990",fontsize=8];']
    for n in g["nodes"]:
        lines.append(f'{q(n["id"])} [label={q(n["label"][:75])},fillcolor={q(colors.get(n["kind"],"#FFFFFF"))}];')
    for e in g["edges"]:lines.append(f'{q(e["from"])} -> {q(e["to"])} [label={q(e["label"])}];')
    return "\n".join(lines+["}"])

def overview(analytics):
    result=analytics.overview()["summary"];overdue=analytics.overdue_payables()["summary"]
    cols=st.columns(4)
    cols[0].metric("Invoices",result["invoice_count"])
    cols[1].metric("Invoiced",result["invoiced"])
    cols[2].metric("Outstanding",result["outstanding"])
    cols[3].metric("Overdue",overdue["overdue_balance"])
    left,right=st.columns(2)
    with left:
        st.subheader("Supplier spend")
        data=analytics.supplier_spend()["summary"]["top_suppliers"]
        if data:
            frame=pd.DataFrame([{"Supplier":x["supplier"],"Amount":x["total_minor"]/100} for x in data])
            st.bar_chart(frame,x="Supplier",y="Amount")
        else:st.info("No invoices in the current scope.")
    with right:
        st.subheader("Category spend")
        data=analytics.category_spend()["summary"]["categories"]
        if data:st.bar_chart(pd.DataFrame([{"Category":x["category"],"Amount":x["line_minor"]/100} for x in data]),x="Category",y="Amount")
        st.caption("Line-item totals exclude invoice-level tax, discount and adjustments.")
    st.subheader("Overdue invoices")
    records=analytics.overdue_payables()["records"]
    if records:
        st.dataframe(pd.DataFrame([{"Invoice":x["number"],"Supplier":x["supplier"],"Due":x["due"],"Balance":money(x["balance_minor"],x["currency"])} for x in records]),hide_index=True,use_container_width=True)
    else:st.info("No overdue invoices in this scope.")

def agent_tab(agent,lock,scope,invoices,mode):
    st.subheader("Multi-tool business assistant")
    persona=st.selectbox("Chameleon persona",list(PERSONAS),help="Persona changes the available tools and analysis focus, not the viewer's identity.")
    st.caption("Allowed tools: "+", ".join(x.replace("_"," ") for x in PERSONAS[persona]))
    with st.form("agent_question"):
        question=st.text_area("Business question",max_chars=800,placeholder="Which supplier has the highest spend and what is overdue?")
        go=st.form_submit_button("Analyze with agent",type="primary")
    if go:
        if not question.strip():st.warning("Enter a business question.")
        else:
            with st.spinner("Selecting and executing read-only tools…"):
                with lock:
                    st.session_state.result=agent.run(question,persona,scope,invoices)
    result=st.session_state.get("result")
    if not result:return
    st.caption(f"Planner: {result['planner']} · Persona: {result['persona']} · {result['elapsed_ms']:.0f} ms · {result['status']}")
    if result["status"]!="answered":st.warning("No accepted model final answer; inspect the deterministic evidence below.")
    st.text(result["answer"])
    st.subheader("Tool execution trace")
    st.dataframe(pd.DataFrame(result["trace"]),hide_index=True,use_container_width=True)
    st.subheader("Auditable evidence")
    for ev in result["evidence"]:
        with st.expander(f"[{ev['evidence_id']}] {ev['tool'].replace('_',' ')} · {ev['matched_count']} matched invoices",expanded=True):
            st.caption("Scope at execution: "+json.dumps(ev["scope"]))
            st.json(ev["summary"])
            if ev["records"]:st.dataframe(pd.DataFrame(ev["records"]),hide_index=True,use_container_width=True)
            if ev["records_truncated"]:st.caption("Showing first 15 matching records; full source IDs in exported trace.")
    st.download_button("Export analysis trace",data=json.dumps(result,indent=2,ensure_ascii=False),file_name="chameleon_analysis.json",mime="application/json")
    st.caption("Citation tags connect the response to tool observations; validate any business decision against the evidence.")

def review_tab(s,store,lock,role):
    st.subheader("Document intake and human review")
    if role!="owner":
        st.info("Read-only workspace: uploads and record creation are unavailable.");return
    from chameleon.ocr import open_page,suggestions
    uploaded=st.file_uploader("Upload a trusted PDF, PNG or JPEG",type=["pdf","png","jpg","jpeg"],accept_multiple_files=False)
    page=st.number_input("PDF page (images use 1)",min_value=1,max_value=12,value=1,step=1)
    if not uploaded:return
    data=uploaded.getvalue();sha=digest(data);filename=Path(uploaded.name.replace("\\","/")).name[:180]
    draft_key=sha+":"+str(page)
    if st.button("Preview and extract fields" if s.mode=="full" else "Preview for manual entry",type="primary"):
        try:
            image=open_page(filename,data,int(page))
            if s.mode=="full":
                with st.spinner("Running Donut locally on CPU…"):
                    with lock:raw=donut().extract(image)
            else:raw={}
            st.session_state.draft={"key":draft_key,"raw":raw,"suggested":suggestions(raw),"image":image}
        except Exception as exc:
            st.error("Document extraction failed. Check PDF/image format and local Donut model setup.")
    draft=st.session_state.get("draft")
    if not draft or draft["key"]!=draft_key:return
    col1,col2=st.columns([1,2])
    with col1:
        st.image(draft["image"],caption=f"{filename} · page {page}",use_container_width=True)
        if s.mode=="full":
            with st.expander("Raw Donut output"):st.json(draft["raw"])
            st.caption(draft["suggested"]["note"])
        else:st.caption("Demo/manual entry. No OCR model is running.")
    with col2:
        st.write("**Confirm the accounting record**")
        st.caption("Read amounts directly from the source; enter explicit decimal values, without currency separators. Line item totals are calculated exactly.")
        if draft["suggested"]["lines"]:st.dataframe(pd.DataFrame(draft["suggested"]["lines"]),hide_index=True,use_container_width=True)
        if draft["suggested"]["total_raw"]:st.caption("Unverified extracted total: "+draft["suggested"]["total_raw"])
        suffix=draft_key[:40]+str(page)
        with st.form("review_"+suffix):
            a,b=st.columns(2)
            supplier=a.text_input("Supplier",max_chars=100)
            number=b.text_input("Invoice number",max_chars=60)
            issued=a.date_input("Issue date",value=date.today())
            due=b.date_input("Due date",value=date.today())
            currency=st.selectbox("Confirmed currency",CURRENCIES)
            defaults=[{"description":x["description"],"category":"Other","quantity":None,"unit_price":""} for x in draft["suggested"]["lines"]] or [{"description":"","category":"Other","quantity":1,"unit_price":""}]
            edited=st.data_editor(pd.DataFrame(defaults),num_rows="dynamic",hide_index=True,use_container_width=True,
                column_config={"description":st.column_config.TextColumn("Description",max_chars=120),"category":st.column_config.SelectboxColumn("Category",options=CATEGORIES,required=True),
                "quantity":st.column_config.NumberColumn("Quantity",min_value=1,max_value=100000,step=1,format="%d"),"unit_price":st.column_config.TextColumn("Unit price (decimal as text)")},key="lines_"+suffix)
            a,b,c=st.columns(3)
            tax=a.text_input("Tax","0.00");discount=b.text_input("Discount","0.00");adjust=c.text_input("Adjustment","0.00")
            reason=st.text_input("Adjustment reason (if nonzero)",max_chars=180)
            a,b=st.columns(2)
            total=a.text_input("Reviewed invoice total");paid=b.text_input("Already paid","0.00")
            confirm=st.checkbox("I verified all fields, currency, totals and source image.")
            submit=st.form_submit_button("Commit reviewed invoice",type="primary")
        if submit:
            if not confirm:st.error("Review and confirm all fields.");return
            try:
                lines=[]
                for entry in edited.to_dict("records"):
                    quantity=entry["quantity"]
                    if quantity is None or pd.isna(quantity) or int(quantity)!=quantity:raise ValueError("Every quantity must be a positive whole number")
                    lines.append(Line(description=str(entry["description"]),category=entry["category"],quantity=int(quantity),unit_minor=minor(str(entry["unit_price"]))))
                invoice=Invoice(supplier=supplier,number=number,issued=issued,due=due,currency=currency,lines=lines,
                        tax_minor=minor(tax),discount_minor=minor(discount),adjustment_minor=minor(adjust),adjustment_reason=reason,
                        total_minor=minor(total),paid_minor=minor(paid),source_sha256=sha,source_name=filename,source_page=int(page),
                        source_kind="donut_reviewed" if s.mode=="full" else "manual_reviewed")
                with lock:
                    if len(store.all())>=2000:raise ValueError("Workspace capacity reached (2,000 invoices)")
                    store.insert(invoice)
                st.session_state.pop("draft",None);st.session_state.notice="Invoice saved with relationships and validated totals.";st.rerun()
            except (ValueError,DuplicateInvoice) as exc:st.error(str(exc))

def main():
    try:s=Settings().validate(auth=True)
    except ValueError as exc:st.error(str(exc));st.stop()
    role=authenticate(s)
    try:store,agent,lock=backend()
    except Exception:st.error("Workspace could not start. Check local model/graph configuration and Docker logs.");st.stop()
    with st.sidebar:
        st.title("Chameleon")
        st.caption("BUSINESS KNOWLEDGE WORKSPACE")
        st.write("**Mode:** "+("Phi-3 + Donut + Neo4j" if s.mode=="full" else "Fixture / manual demo"))
        st.write("**Access:** "+role)
        if not s.public_fixture and st.button("Sign out"):
            st.session_state.clear();st.rerun()
        currency=st.selectbox("Analysis currency",CURRENCIES)
        as_of=st.date_input("As-of date",value=date(2025,12,15) if s.mode=="demo" else date.today())
        start=st.date_input("Issued from (optional)",value=None)
        end=st.date_input("Issued through (optional)",value=None)
        st.caption("No currency conversion. Only invoices issued on or before the as-of date enter analytics.")
    try:scope=Scope(currency=currency,as_of=as_of,start=start,end=end)
    except ValueError as exc:st.error(str(exc));st.stop()
    with lock:invoices=store.all()
    analytics=Analytics(invoices,scope)
    st.title("Business Chameleon Agent")
    st.write("Document intelligence, relationship-aware finance analytics and role-adaptive local AI.")
    if s.public_fixture:st.info("Public read-only synthetic demo. The Phi-3 and Donut models are not running here.")
    elif s.mode=="demo":st.info("Demo mode: deterministic tool router and SQLite. Switch to full profile for actual Phi-3, Donut and Neo4j.")
    if "notice" in st.session_state:st.success(st.session_state.pop("notice"))
    tabs=st.tabs(["Overview","Agent","Document intake","Knowledge graph","Invoice register"])
    with tabs[0]:overview(analytics)
    with tabs[1]:agent_tab(agent,lock,scope,invoices,s.mode)
    with tabs[2]:review_tab(s,store,lock,role)
    with tabs[3]:
        st.subheader("Relationship explorer")
        limit=st.slider("Invoices to visualize (all currencies, not filtered by analysis scope)",1,10,5)
        with lock:g=store.graph(limit)
        st.caption(f"{len(g['nodes'])} nodes · {len(g['edges'])} edges · "+("Neo4j traversal" if s.mode=="full" else "Fixture graph projection"))
        if g["nodes"]:st.graphviz_chart(dot_graph(g),use_container_width=True)
        else:st.info("No graph nodes.")
        st.download_button("Export graph JSON",json.dumps(g,indent=2),file_name="knowledge_graph.json",mime="application/json")
    with tabs[4]:
        st.subheader("Invoice register")
        st.caption("Current currency/date scope")
        if analytics.rows:
            table=scoped_table(analytics.rows);st.dataframe(table,hide_index=True,use_container_width=True)
            # Prevent spreadsheet-formula execution from document-provided cell strings.
            safe_table=table.apply(lambda column:column.map(lambda x: "'"+x if isinstance(x,str) and x.lstrip().startswith(("=","+","-","@","\t","\r")) else x))
            st.download_button("Download register CSV",safe_table.to_csv(index=False),file_name="invoice_register.csv",mime="text/csv")
        else:st.info("No invoices in this scope.")

if __name__=="__main__":main()
