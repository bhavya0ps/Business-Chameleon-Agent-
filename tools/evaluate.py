"""Compare expected persona tool routes, not factual answer correctness."""
import argparse,json,statistics
from pathlib import Path
from chameleon.config import Settings,ROOT
from chameleon.store import build_store
from chameleon.analytics import Scope
from chameleon.agent import Agent

CASES=[
 ("Finance","Show overview and overdue payables.",{"overview","overdue_payables"}),
 ("Procurement","Show supplier spend and category spend.",{"supplier_spend","category_spend"}),
 ("Operations","Show category spend and overview.",{"category_spend","overview"}),
 ("Risk","Show supplier concentration risk and overdue balances.",{"risk_flags","overdue_payables"}),
 ("Finance","Find invoice AN-251.",{"invoice_lookup"}),
 ("Procurement",'Profile supplier "Aster Networks".',{"supplier_profile"}),
]
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--full",action="store_true",help="Use configured full stack, verify it is full")
    p.add_argument("--output",default=str(ROOT/"reports/agent_evaluation.local.json"))
    a=p.parse_args()
    s=Settings().validate() if a.full else Settings(mode="demo",db_path=":memory:",seed=True)
    if a.full and s.mode!="full":raise SystemExit("Full mode not configured")
    store=build_store(s);agent=Agent(s);results=[]
    try:
        for persona,q,expected in CASES:
            result=agent.run(q,persona,Scope(),store.all())
            actual={e["tool"] for e in result["evidence"]}
            results.append({"persona":persona,"question":q,"expected_tools":sorted(expected),"actual_tools":sorted(actual),
                "required_tools_used":expected<=actual,"accepted_answer":result["status"]=="answered","status":result["status"],
                "elapsed_ms":result["elapsed_ms"],"trace":result["trace"]})
    finally:agent.close();store.close()
    report={"mode":s.mode,"model":"Phi-3" if s.mode=="full" else "deterministic rule router","cases":len(results),
        "required_routes_met":sum(r["required_tools_used"] for r in results),"accepted_answers":sum(r["accepted_answer"] for r in results),
        "median_ms":round(statistics.median(r["elapsed_ms"] for r in results),3),"results":results,
        "limitation":"Fixed synthetic prompts; routing coverage and citation syntax only. No factual accuracy, OCR accuracy or VRAM claim."}
    Path(a.output).write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="results"},indent=2))
if __name__=="__main__":main()
