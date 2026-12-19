FROM python:3.12-slim AS demo
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
WORKDIR /app
COPY requirements*.txt ./
RUN pip install -r requirements.txt -r requirements-core.txt
COPY app.py public_demo.py ./
COPY chameleon chameleon
COPY tools tools
COPY .streamlit .streamlit
RUN groupadd -r chameleon && useradd -r -m -g chameleon chameleon && mkdir -p /app/runtime && chown chameleon:chameleon /app/runtime
USER chameleon
EXPOSE 8501
CMD ["streamlit","run","app.py","--server.address","0.0.0.0","--server.port","8501"]

FROM demo AS full
USER root
RUN pip install 'torch>=2.6,<3' torchvision --index-url https://download.pytorch.org/whl/cpu && pip install -r requirements-full.txt
ENV HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1 LANGCHAIN_TRACING_V2=false LANGSMITH_TRACING=false ANONYMIZED_TELEMETRY=false
USER chameleon
