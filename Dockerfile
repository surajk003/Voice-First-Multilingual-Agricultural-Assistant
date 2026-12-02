FROM python:3.11-slim
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY pyproject.toml ./
COPY agri_assistant ./agri_assistant
COPY data ./data
COPY eval ./eval
RUN pip install --no-cache-dir . celery redis psycopg2-binary
# Heavy models are optional: build with --build-arg EXTRAS=models for real ASR/embeddings/reranker
ARG EXTRAS=""
RUN if [ -n "$EXTRAS" ]; then pip install --no-cache-dir ".[${EXTRAS}]"; fi
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["uvicorn", "agri_assistant.api.main:app_factory", "--factory", "--host", "0.0.0.0", "--port", "8000"]
