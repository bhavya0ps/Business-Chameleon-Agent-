"""Sample total NVIDIA GPU memory use from host while performing a real full-stack demo."""
import argparse,json,subprocess,time
from pathlib import Path
from datetime import datetime,timezone
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--seconds",type=int,default=120)
    p.add_argument("--gpu",default="0")
    p.add_argument("--output",default="reports/gpu_memory.local.json")
    a=p.parse_args()
    if not 5<=a.seconds<=900:raise SystemExit("Choose 5–900 seconds.")
    samples=[];start=time.monotonic();name="";total=0
    try:
        while time.monotonic()-start<a.seconds:
            output=subprocess.check_output(["nvidia-smi","-i",a.gpu,"--query-gpu=name,memory.used,memory.total","--format=csv,noheader,nounits"],text=True,timeout=5)
            fields=[x.strip() for x in output.strip().split(",")]
            name,used,total=fields[0],int(fields[1]),int(fields[2])
            samples.append({"elapsed_s":round(time.monotonic()-start,2),"used_mib":used})
            time.sleep(0.5)
    except (FileNotFoundError,subprocess.SubprocessError,ValueError,IndexError):raise SystemExit("Cannot read NVIDIA GPU; no measurement recorded.")
    peak=max(x["used_mib"] for x in samples)
    report={"generated_utc":datetime.now(timezone.utc).isoformat(),"gpu":name,"gpu_index":a.gpu,"total_mib":total,"baseline_mib":samples[0]["used_mib"],
            "peak_mib":peak,"peak_under_8gib":peak<8192,"samples":samples,
            "note":"Total device allocation includes other processes. Start before model load, exercise Donut and multi-tool queries, and record whether all operations succeed. Sampling may miss brief peaks."}
    target=Path(a.output);target.parent.mkdir(parents=True,exist_ok=True);target.write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps({k:v for k,v in report.items() if k!="samples"},indent=2))
if __name__=="__main__":main()
