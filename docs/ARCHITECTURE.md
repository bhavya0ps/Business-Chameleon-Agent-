# Business Chameleon architecture

```mermaid
flowchart TD
    U[Streamlit owner] --> A[Upload PDF/image]
    A --> B[Local Donut OCR-free parsing on CPU]
    B --> C[Unverified receipt draft]
    C --> D[Human review & exact invoice validation]
    D --> E[(Neo4j persistent graph)]
    V[Streamlit owner/viewer] --> Q[Question + persona + currency/date scope]
    E --> F[Fixed Cypher: authorized graph snapshot]
    F --> G[Deterministic analytics functions]
    Q --> H[LangChain + Phi-3 Q4 GGUF]
    H --> I[Strict JSON action validation]
    I --> J[Persona allow-list and typed StructuredTool]
    J --> G
    G --> K[Evidence-tagged observation]
    K --> H
    H --> L[Bounded final response + citation tag validation]
    L --> M[Answer, evidence table, trace and export]
    E --> N[Graph explorer: fixed traversal]
```

## Graph schema

```
(Supplier)-[:ISSUED]->(Invoice)-[:FROM_SOURCE]->(SourceDocument)
(Invoice)-[:CONTAINS]->(LineItem)-[:OF_PRODUCT]->(Product)
(LineItem)-[:IN_CATEGORY]->(Category)
```
Nodes have unique stable keys. Supplier and invoice number are normalized for
duplicate detection, not fuzzy entity resolution. Source key = SHA-256 of
original file bytes plus page number. Each graph write includes all new
nodes/edges in a single parameterized transaction; unique constraints prevent
duplicate invoice identity/source. Invoice canonical JSON retains validated
fields; the UI retrieves graph relationships through a fixed traversal query.
No model-generated Cypher is used. Analytics operate on a consistent snapshot
from graph invoices, not on model-invented query results. Limit 2,000 invoices
via the app; graph explorer is bounded to 10 invoices and 400 rows.

## Donut
Donut is an OCR-free vision/encoder-decoder document parsing model, not
traditional raw OCR. CORD-v2 fine-tuning provides receipt fields (e.g. menu
names, amounts, total); it is not a universal invoice parser. PDF pages are
rasterized with PyMuPDF; PNG/JPEG converted to bounded RGB images. Reviewers
confirm dates, supplier, number, currency, line descriptions, categories,
quantities and prices, tax/discount/adjustment, total and recorded paid.
Raw model numbers may have separators or foreign formats; we never guess a
locale or silently convert them. Exact reconciliation required; positive
adjustment or negative adjustment must have a reason.

## Agent loop
1. Select business persona and scope. All stored records are reviewed, not
   raw OCR text. Scope fixes currency and issue-date range; as-of limits
   included issues, date-based overdue flag uses due < as-of.
2. Phi-3 receives a compact catalog of allowed tools, user question and prior
   bounded observations. LangChain prompt and ChatOpenAI wrapper point to the
   local OpenAI-compatible llama.cpp HTTP server. JSON object output is
   constrained by the server; no dependency on native tool-call tokens.
3. Parse JSON action with exactly tool/args or final. Validate argument
   schema; reject unknown tools, persona-denied actions, repeated calls,
   malformed JSON and extra arguments.
4. Invoke typed read-only LangChain StructuredTool. Exact calculations are
   implemented in Python on the reviewed snapshot. Observations receive E IDs.
5. Return evidence to Phi-3. Accept a final only with references to actual
   observations. Step limit defaults to 5; model errors/timeouts report failure.
6. Show deterministic evidence independently of model prose. Citation syntax
   validation is not a factual entailment test. Never allow model to make
   purchases, payments, writes, run code, access shell/files or the internet.

## Persona matrix
| Persona | Tools |
|---|---|
| Finance | overview, overdue_payables, supplier_spend, invoice_lookup |
| Procurement | supplier_spend, supplier_profile, category_spend, invoice_lookup |
| Operations | overview, category_spend, supplier_profile, invoice_lookup |
| Risk | risk_flags, overdue_payables, supplier_spend, invoice_lookup |

Owner/viewer passwords govern user interface writes. Persona limits the choice of
agent tools only. There is no field-level RBAC or tenant isolation.

## Privacy/operational boundaries
- Neo4j and llama.cpp only on internal Docker backend network, no host ports.
- Streamlit host port is loopback; viewer/owner secrets generated per setup.
- Runtime local models, disabled LangChain tracing and Hugging Face offline flags.
- Original files stay with user; stored reviewed records and source hashes are
  plaintext, not encrypted. Back up named Docker graph volume; no secure delete.
- Imported trusted files only; size & pixel/page caps reduce resource usage,
  not malicious parser exploitation. Public deployment needs identity provider,
  ingress timeout/rate limit, encryption, auditing, policies, operational hardening.
