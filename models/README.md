# Required full-profile models

Run `python tools/prepare_models.py` with network access once. It downloads:
- Microsoft Phi-3 Mini 4K Instruct **Q4_K_M** GGUF, exact filename
  Phi-3-mini-4k-instruct-q4.gguf (approximately 2.2 GiB/2.39 GB on Hugging Face).
- Naver Donut base fine-tuned on CORD-v2, to models/donut.

Model files are not embedded in this archive. No alternate cloud LLM is used.
The Phi file SHA-256 is verified against official Hugging Face metadata. For Donut
the download script records file hashes and requested revision; independently
verify model provenance and licenses. Use a specific repository commit for
reproducible acquisition. A changed checkpoint requires updating/verifying its
hash, not disabling verification. Do not commit model weights into Git.

Direct source:
https://huggingface.co/microsoft/Phi-3-mini-4k-instruct-gguf
https://huggingface.co/naver-clova-ix/donut-base-finetuned-cord-v2
