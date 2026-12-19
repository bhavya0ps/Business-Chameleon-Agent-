"""Local standalone Streamlit demo; does not use Phi-3 or Donut."""
from pathlib import Path
import os,sys,subprocess
ROOT=Path(__file__).resolve().parents[1]
if not (ROOT/".env").is_file():raise SystemExit("Run python tools/setup_env.py first")
for line in (ROOT/".env").read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        k,v=line.split("=",1);os.environ.setdefault(k,v)
os.environ.update(APP_MODE="demo",PUBLIC_FIXTURE_ONLY="false",DB_PATH=str(ROOT/"runtime/demo.sqlite3"))
subprocess.run([sys.executable,"-m","streamlit","run","app.py","--server.address","127.0.0.1","--server.port","8501"],cwd=ROOT,check=True)
