"""Run INSIDE full app container after models are loaded: actual integrations."""
import json
from pathlib import Path
from datetime import date
from chameleon.config import Settings,ROOT
from chameleon.store import build_store
from chameleon.agent import Agent
from chameleon.analytics import Scope
from chameleon.ocr import DonutOCR
from PIL import Image,ImageDraw
def main():
    s=Settings().validate()
    if s.mode!="full":raise SystemExit("Full model stack required")
    store=build_store(s);agent=Agent(s)
    try:
        result=agent.run("Show outstanding balance and overdue invoices. Use both relevant tools.","Finance",Scope(as_of=date(2025,12,15)),store.all())
        image=Image.new("RGB",(500,450),"white");d=ImageDraw.Draw(image)
        for idx,text in enumerate(["FICTIONAL SHOP","RECEIPT #001","Notebook 1 x 5.00","Subtotal 5.00","Total 5.00"]):
            d.text((40,40+idx*40),text,fill="black")
        raw=DonutOCR(s).extract(image)
        report={"mode":"full","model":s.llm_model,"graph_nodes":len(store.graph(5)["nodes"]),
                "agent_status":result["status"],"agent_tool_calls":len(result["evidence"]),"agent_elapsed_ms":result["elapsed_ms"],
                "ocr_structured_output":isinstance(raw,dict),"ocr_accuracy":"not graded (synthetic image)"}
        print(json.dumps(report,indent=2))
        if result["status"]!="answered" or not result["evidence"] or not isinstance(raw,dict):raise SystemExit(1)
    finally:agent.close();store.close()
if __name__=="__main__":main()
