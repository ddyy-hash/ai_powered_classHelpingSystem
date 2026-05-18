FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PYTHONPATH=/app/backend

WORKDIR /app/backend

RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir \
    fastapi>=0.109.0 \
    "uvicorn[standard]>=0.27.0" \
    httpx>=0.26.0 \
    pydantic>=2.5.3

COPY backend/services ./services

EXPOSE 8010

CMD ["python", "-m", "uvicorn", "services.knowledge.vlm.sidecar_app:app", "--host", "0.0.0.0", "--port", "8010"]
