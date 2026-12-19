# Project report/viva

**Problem:** Businesses receive invoices, receipts and purchase records in
document formats, and analysts need trustworthy spend, supplier and due-date
relationships without sending sensitive source material to a hosted LLM.

**Objective:** Build an offline-first business assistant that transforms document
images to human-reviewed structured records, links them through a knowledge
graph and answers scope-bound questions using a local language model that calls
read-only typed tools.

**Major contributions:** multi-modal document parsing, normalized graph schema,
exact-money validation, explicit source lineage, persona-driven bounded tool
loop, deterministic evidence export and CPU/GPU deployment profiles.

## Demonstration sequence
1. Show exact Phi-3 model file, quantization and llama.cpp logs.
2. Upload synthetic receipt 01, display Donut draft, manually verify against source.
3. Commit validated receipt and show Neo4j relationship graph.
4. Ask Finance about overdue payables and total balance; inspect tool trace.
5. Switch Procurement and review supplier/category spend.
6. Ask Risk for supplier concentration. Explain threshold flag is not fraud proof.
7. Login as viewer and demonstrate no ingestion.
8. Show tests, real full evaluator results and VRAM monitor output only if run.

## Viva questions and concise answers
- **Why Donut?** It maps document images to structured tokens without a separate
  conventional OCR engine. CORD fine-tuning specializes in receipts; review is needed.
- **Why Neo4j?** Graph nodes and relationships link suppliers, invoices, source pages,
  products and categories. Cypher queries traverse these relationships.
- **Why Phi-3 Mini Q4?** Compact 3.8B instruction model with 4-bit quantized GGUF
  weights for local inference; actual memory and accuracy must be measured.
- **Why LangChain?** It orchestrates local model prompts and typed tool invocation.
  Explicit controller limits permitted actions and steps.
- **What is an agent?** A model chooses a tool, observes its result and can make
  another decision before producing an evidence-cited answer.
- **Why not let model calculate totals?** Numeric calculations use integer minor units
  and reconciliation in code. Model fluency does not guarantee accounting correctness.
- **What changes between personas?** Available read-only tools and intended task focus,
  not underlying user privileges.
- **What is grounding?** Response links to actual tool observations. Syntax validation
  is not proof that every model claim is accurate.
- **Does it really work offline?** After downloading models and Docker images, core
  inference, OCR and graph run locally. A shared live URL requires network transport.
- **Can I claim 8GB VRAM?** Only a target until measured under the full stack.

Resume wording before real validation:
"Built an offline-first prototype for document-reviewed business analytics with
Phi-3 Q4 GGUF, Donut and Neo4j integration, a bounded LangChain agent and Streamlit.
Implemented source-traceable deterministic tools and evaluated the core logic on
synthetic data." Add actual GPU/OCR/model outcomes after testing.
