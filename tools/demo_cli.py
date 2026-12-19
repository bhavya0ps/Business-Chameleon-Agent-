"""Core smoke run requiring no Streamlit, Neo4j, Donut or Phi-3."""
import json
from pathlib import Path
from chameleon.config import Settings,ROOT
from chameleon.store import build_store
from chameleon.agent import Agent
from chameleon.analytics import Scope

def main():
    s=Settings(mode="demo",db_path=":memory:",seed=True)
    store=build_store(s);agent=Agent(s)
    questions=[("Finance","Show overview and overdue payables"),("Procurement","Rank supplier spend and category spend"),
               ("Operations","Show category spend and overview"),("Risk","Show supplier concentration risk and overdue balances"),
               ("Finance","Find invoice AN-251")]
    try:
        results=[agent.run(q,p,Scope(),store.all()) for p,q in questions]
        report={"mode":"deterministic_fixture_only","invoice_count":len(store.all()),"results":results,
                "answered":sum(r["status"]=="answered" for r in results)}
        target=ROOT/"reports/demo_agent_run.json"
        target.write_text(json.dumps(report,indent=2)+"\n")
        print(json.dumps({"answered":report["answered"],"queries":len(results),"graph_nodes":len(store.graph()["nodes"]),"tools_completed":sum(len(r["evidence"]) for r in results)},indent=2))
        if report["answered"]!=len(results):raise SystemExit(1)
    finally:agent.close();store.close()
if __name__=="__main__":main()
