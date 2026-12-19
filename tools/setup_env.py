from pathlib import Path
import os,secrets
ROOT=Path(__file__).resolve().parents[1]
target=ROOT/".env"
if target.exists(): raise SystemExit(".env exists; refusing to overwrite.")
content=(ROOT/".env.example").read_text()
for name,placeholder in [("OWNER_PASSWORD","REPLACE_OWNER"),("VIEWER_PASSWORD","REPLACE_VIEWER"),("NEO4J_PASSWORD","REPLACE_NEO4J")]:
    content=content.replace(placeholder,secrets.token_urlsafe(32))
with target.open("x") as f:f.write(content)
try:os.chmod(target,0o600)
except OSError:pass
print("Generated .env. Use OWNER_PASSWORD for ingestion; VIEWER_PASSWORD for read-only demonstrations. Keep .env private.")
