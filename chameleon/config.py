from dataclasses import dataclass,field
from pathlib import Path
from urllib.parse import urlparse
import os
ROOT=Path(__file__).resolve().parents[1]

@dataclass
class Settings:
    mode:str=field(default_factory=lambda:os.getenv("APP_MODE","demo"))
    db_path:str=field(default_factory=lambda:os.getenv("DB_PATH",str(ROOT/"runtime/demo.sqlite3")))
    neo4j_uri:str=field(default_factory=lambda:os.getenv("NEO4J_URI","bolt://neo4j:7687"))
    neo4j_password:str=field(default_factory=lambda:os.getenv("NEO4J_PASSWORD",""))
    model_root:Path=field(default_factory=lambda:Path(os.getenv("MODEL_ROOT",str(ROOT/"models"))))
    llm_url:str=field(default_factory=lambda:os.getenv("LLM_URL","http://127.0.0.1:8080/v1"))
    llm_model:str=field(default_factory=lambda:os.getenv("LLM_MODEL","phi-3-mini"))
    threads:int=field(default_factory=lambda:int(os.getenv("CPU_THREADS","4")))
    max_steps:int=field(default_factory=lambda:int(os.getenv("AGENT_MAX_STEPS","5")))
    seed:bool=field(default_factory=lambda:os.getenv("SEED_DEMO","true").lower()=="true")
    public_fixture:bool=field(default_factory=lambda:os.getenv("PUBLIC_FIXTURE_ONLY","false").lower()=="true")
    owner_password:str=field(default_factory=lambda:os.getenv("OWNER_PASSWORD",""))
    viewer_password:str=field(default_factory=lambda:os.getenv("VIEWER_PASSWORD",""))

    def validate(self,auth=False):
        if self.mode not in ("demo","full"):raise ValueError("APP_MODE must be demo or full")
        if not 1<=self.threads<=32 or not 2<=self.max_steps<=6:raise ValueError("Invalid limits")
        if self.public_fixture and (self.mode!="demo" or self.db_path!=":memory:" or not self.seed):
            raise ValueError("Public demo must use seeded in-memory fixture mode")
        if self.mode=="full":
            p=urlparse(self.llm_url)
            if p.scheme!="http" or p.hostname not in ("127.0.0.1","localhost","::1","phi","host.docker.internal") or p.path.rstrip("/")!="/v1" or p.username or p.password or p.query or p.fragment:
                raise ValueError("LLM_URL must be a fixed trusted local /v1 endpoint")
            d=urlparse(self.neo4j_uri)
            if d.scheme!="bolt" or d.hostname not in ("127.0.0.1","localhost","::1","neo4j","host.docker.internal") or d.username or d.password or d.path not in ("","/") or d.query or d.fragment:
                raise ValueError("NEO4J_URI must refer to the local graph")
            if len(self.neo4j_password)<16 or self.neo4j_password.startswith("REPLACE_"):raise ValueError("Generate Neo4j password")
        if auth and not self.public_fixture:
            pw=(self.owner_password,self.viewer_password)
            if any(len(x)<20 or x.startswith("REPLACE_") for x in pw) or pw[0]==pw[1]:
                raise ValueError("Generate distinct owner and viewer passwords using setup_env.py")
        return self
