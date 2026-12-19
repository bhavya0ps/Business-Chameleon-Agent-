"""Community Cloud entry point: read-only fictional fixture, never connects to model or private DB."""
import os
os.environ.update(APP_MODE="demo",DB_PATH=":memory:",PUBLIC_FIXTURE_ONLY="true",SEED_DEMO="true")
from app import main
main()
