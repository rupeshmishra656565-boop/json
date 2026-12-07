# Backend — FastAPI (Google Cloud JSON Extractor)
# Build: docker build -t json-extractor-backend ./backend
# Run:   docker run -p 8000:8000 --env-file backend/.env json-extractor-backend
# In production the hosting platform (Render / Railway / Docker Compose)
# sets $PORT and all env vars from its dashboard — never bake secrets
# into this image.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# curl is only for the container healthcheck below.
RUN apt-get update && apt-get install -y --no-install-recommends curl \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

# Hosting platforms set $PORT (Render/Railway) — default 8000 locally.
# --proxy-headers lets uvicorn trust X-Forwarded-Proto from the platform
# so Secure cookies and https redirects work behind its proxy.
CMD sh -c "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers"

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD curl -fsS "http://localhost:${PORT:-8000}/health" || exit 1
