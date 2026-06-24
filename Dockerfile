FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    STREAMLIT_BROWSER_GATHER_USAGE_STATS=false

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends build-essential curl libgomp1 \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install -r requirements.txt

COPY app.py api_server.py rag_engine.py ingest_to_vector.py seed_chroma.py access_matrix.md ./

EXPOSE 8501 8502

CMD ["sh", "-c", "python seed_chroma.py && python api_server.py --host=0.0.0.0 --port=${RAG_API_PORT:-8502} & streamlit run app.py --server.address=0.0.0.0 --server.port=${CHATBOT_INTERNAL_PORT:-8501}"]
