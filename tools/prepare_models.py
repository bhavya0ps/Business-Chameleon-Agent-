"""One-time online download of the exact Microsoft 4-bit GGUF and Donut model."""
import argparse,hashlib,json
from pathlib import Path
from huggingface_hub import hf_hub_download,snapshot_download
ROOT=Path(__file__).resolve().parents[1]
PHI_REPO="microsoft/Phi-3-mini-4k-instruct-gguf"
PHI_FILE="Phi-3-mini-4k-instruct-q4.gguf"
# Microsoft artifact SHA256 from Hugging Face file metadata at project creation.
PHI_SHA="8a83c7fb9049a9b2e92266fa7ad04933bb53aa1e85136b7b30f1b8000ff2edef"
DONUT_REPO="naver-clova-ix/donut-base-finetuned-cord-v2"
def checksum(path):
    h=hashlib.sha256()
    with Path(path).open("rb") as f:
        for block in iter(lambda:f.read(1024*1024),b""):h.update(block)
    return h.hexdigest()
def main():
    p=argparse.ArgumentParser()
    p.add_argument("--phi-only",action="store_true")
    p.add_argument("--phi-revision",default="main")
    p.add_argument("--donut-revision",default="main")
    a=p.parse_args()
    dest=ROOT/"models";dest.mkdir(exist_ok=True)
    phi=hf_hub_download(repo_id=PHI_REPO,filename=PHI_FILE,revision=a.phi_revision,local_dir=dest)
    actual=checksum(phi)
    if actual!=PHI_SHA:raise SystemExit("Phi-3 checksum differs from verified artifact. Stop and verify source before loading.")
    report={"phi":{"repository":PHI_REPO,"file":PHI_FILE,"sha256":actual,"revision_requested":a.phi_revision,"bytes":Path(phi).stat().st_size,"quantization":"Q4_K_M"}}
    if not a.phi_only:
        path=Path(snapshot_download(repo_id=DONUT_REPO,revision=a.donut_revision,local_dir=dest/"donut",
              ignore_patterns=["*.h5","*.ot","*.onnx","*.tflite","flax_model.msgpack"]))
        artifacts=[f for f in path.rglob("*") if f.is_file() and ".cache" not in f.parts]
        report["donut"]={"repository":DONUT_REPO,"revision_requested":a.donut_revision,"files":[{"path":str(f.relative_to(path)),"sha256":checksum(f),"bytes":f.stat().st_size} for f in sorted(artifacts)]}
    (dest/"manifest.local.json").write_text(json.dumps(report,indent=2)+"\n")
    print("Model download verified. Keep local paths and manifest private; runtime will use local weights.")
if __name__=="__main__":main()
