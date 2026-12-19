# Validation summary — 19 December 2026

## Actually executed
- **32/32 automated core tests passed** (Python 3.12; see test_run.txt).
  Tested exact minor-unit money parsing/reconciliation, invoice constraints,
  duplicate prevention, persistent SQLite fallback, graph projection edges,
  currency/date-scoped business metrics, typed tool arguments, mocked multi-step
  actions, denied tool calls, duplicate calls, invalid refs and step limits,
  fixture router, actual image opening and PDF rasterization.
- Five fixture-mode business requests produced five accepted answers, nine
  tool observations and 51 projected graph nodes from ten fictional invoices
  (see demo_agent_run.json).
- Six routing evaluation cases: six used all expected tools; six had accepted
  citation-tagged answers. Median 0.225 ms in the deterministic fixture router
  on this machine (demo_evaluation.json). This is **not Phi-3 latency**.
- Python compilation, Compose YAML, Streamlit TOML and JSON parsing succeeded.
- Bundled synthetic receipts generated as PDF with separate human ground truth.

## Not executed / honest limits
Streamlit, Neo4j, LangChain, Transformers, PyTorch, Docker, NVIDIA GPU and model
weights were not available in the build environment. Therefore no real Streamlit
browser interaction/render check, Neo4j constraint/query execution, Donut OCR,
Phi-3 LangChain inference or actual GPU-memory benchmark was performed. The
full integrations and exact-model downloader are implemented, but model and
service runtime compatibility are unverified. Test scripts for actual full-path
verification are provided; none of the fixture metrics establishes neural
model/receipt accuracy or an 8 GB memory guarantee.

The model weights are not inside this ZIP (official GGUF alone is multiple GB).
The explicit download step verifies the Microsoft Q4 file hash from published
metadata; Donut file hashes are recorded after download. Dependency versions
are ranges, not a tested resolved lockfile. No external live URL was created:
deployment instructions let the owner generate one from their running machine or
a public read-only fixture app on Community Cloud.
