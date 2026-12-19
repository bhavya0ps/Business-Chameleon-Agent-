# Model evaluation checklist

## Verified separately
- Core accounting validation, duplicates, SQLite fallback and deterministic
  tools: automated unit tests.
- Agent orchestration parsing, allow-list, repetition, step limits and citation
  constraints: scripted responses; these are not tested Phi-3 outputs.
- PDF rendering and image loading: actual synthetic file tests.
- Demo routing: fictional dataset, six tasks, deterministic router;
  not neural reasoning accuracy.

## Full inference acceptance
Run full stack on GPU or CPU, then `python -m tools.full_smoke` in the app
container. Document exact model file SHA-256, Donut revision manifest, llama.cpp
image version, Neo4j version, CPU, RAM, GPU and driver versions. Record whether
all three actual services completed. Test new source PDF receipts from data/
and additional varied trusted receipts. Compare raw Donut extracted fields
against independently reviewed ground truth; separately record review accuracy
and review time. Use raw field exact match (after documented normalization)
and missing-field rate; never score reviewed manual entries as OCR successes.

Run tools.evaluate --full to compare expected with actual tool routes.
Record accepted-answer count, denied/invalid action rate, repeated tools, step
limits, and latency. Independently verify generated claims against immutable
deterministic tool evidence. The provided synthetic evaluation does not grade
factual answer correctness or hallucination rate. Increase sample diversity and
test innocuous instruction-bearing receipt strings; these are untrusted data,
not instructions to the agent. Always keep tool side effects disabled.

## 8 GB VRAM target
Phi-3 weights are a few gigabytes; that is not total VRAM use. Additional
context/KV buffers, compute buffers and other processes consume memory.
Donut is configured CPU-only to avoid co-resident model contention. Sample with
NVIDIA monitor on the actual 8 GB GPU during loading and the full workload.
Report loaded baseline and peak total device allocation, successful completion,
context, GPU layers and response times. Sampling can miss transients; record GPU
OOM/driver failures. Do not claim the 8 GB target has been achieved until verified.
