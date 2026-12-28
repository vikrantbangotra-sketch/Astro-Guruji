FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8765 \
    WEB_CONCURRENCY=1 \
    APP_DOMAIN=https://thegajakesari.com

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    libc6-dev \
    libglib2.0-0 \
    libgomp1 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt

COPY app.py db.py llm_proxy.py acharya_service.py agent_engine.py mcp_server.py safety_guard.py rate_limiter.py SOUL.md SKILL.md ./
COPY migrations/ ./migrations/
COPY scripts/ ./scripts/
COPY references/ ./references/
COPY static/ ./static/

RUN useradd --create-home --shell /usr/sbin/nologin appuser \
    && mkdir -p /app/data \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8765

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; port = os.environ.get('PORT', '8765'); urllib.request.urlopen(f'http://127.0.0.1:{port}/health', timeout=4).read()"

CMD ["sh", "-c", "uvicorn app:api --host 0.0.0.0 --port ${PORT:-8765} --workers ${WEB_CONCURRENCY:-1}"]
