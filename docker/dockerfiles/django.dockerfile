# Base image
FROM python:3.13-slim-bookworm

# Environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PATH="/root/.local/bin:$PATH"

# Build argument
ARG APP_DIR=backend/django

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    gcc \
    python3-dev \
    musl-dev \
    libpq-dev \
    curl \
    postgresql-client \
    chromium \
    chromium-driver \
    && rm -rf /var/lib/apt/lists/*

# Tell Playwright to use system Chromium
ENV PLAYWRIGHT_BROWSERS_PATH=/usr
ENV PLAYWRIGHT_SKIP_BROWSER_DOWNLOAD=1

# Install uv (faster Python builds)
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# Copy requirements from django directory
COPY ${APP_DIR}/requirements.txt .

# Install Python dependencies with uv caching for faster rebuilds
# Use --break-system-packages to override Debian/Python 3.13 safety limits
RUN --mount=type=cache,target=/root/.cache/uv \
    uv pip install --system --break-system-packages \
    --index-strategy unsafe-best-match \
    -r requirements.txt

# Download spaCy model
RUN python -m spacy download en_core_web_sm

# Copy Django project files
COPY ${APP_DIR} .

# Create non-root user for security
RUN useradd -m -u 1000 django && \
    chown -R django:django /app

# Switch to non-root user
USER django

# Expose Django port
EXPOSE 8000

# Health check for Django with Uvicorn
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD curl -f http://localhost:8000/health/ || exit 1

# Default command
CMD ["uvicorn", "config.asgi:application", "--host", "0.0.0.0", "--port", "8000", "--reload"]