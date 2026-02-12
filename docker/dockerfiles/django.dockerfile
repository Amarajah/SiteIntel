FROM python:3.13-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/root/.local/bin:$PATH"

ARG APP_DIR=backend/django
WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    python3-dev \
    musl-dev \
    libpq-dev \
    curl \
    postgresql-client \
    wget \
    gnupg \
    ca-certificates \
    && rm -rf /var/lib/apt/lists/*

RUN curl -LsSf https://astral.sh/uv/install.sh | sh

COPY ${APP_DIR}/requirements.txt .
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --break-system-packages \
    --index-strategy unsafe-best-match \
    -r requirements.txt

# Install browser as root into /ms-playwright
# No SKIP_DOWNLOAD, no conflicting vars — just install it
RUN PLAYWRIGHT_BROWSERS_PATH=/ms-playwright python -m playwright install-deps chromium && \
    PLAYWRIGHT_BROWSERS_PATH=/ms-playwright python -m playwright install chromium && \
    chmod -R 755 /ms-playwright

RUN python -m spacy download en_core_web_sm

COPY ${APP_DIR} .

RUN useradd -m -u 1000 appuser && \
    chown -R appuser:appuser /app

USER appuser

# Set AFTER user switch so runtime picks it up
ENV PLAYWRIGHT_BROWSERS_PATH=/ms-playwright

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health/ || exit 1

CMD ["uvicorn", "config.asgi:application", "--host", "0.0.0.0", "--port", "8000", "--reload"]