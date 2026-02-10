# Celery Worker Dockerfile (based on Django)
FROM python:3.13-slim-bookworm

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV C_FORCE_ROOT=true

# Build argument - tells us which directory has the Django code
ARG APP_DIR=backend/django

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    postgresql-client \
    gcc \
    python3-dev \
    musl-dev \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements from the Django directory
COPY ${APP_DIR}/requirements.txt .

# Install Python dependencies
RUN pip install --upgrade pip && \
    pip install --no-cache-dir -r requirements.txt

# Download spaCy model
RUN python -m spacy download en_core_web_sm

# Copy Django project files
COPY ${APP_DIR} .

# Create non-root user
RUN useradd -m -u 1000 celery && \
    chown -R celery:celery /app

# Switch to non-root user
USER celery

# Health check for Celery (checks if worker is responding)
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD celery -A config inspect ping -d celery@$HOSTNAME || exit 1

# Default command (can be overridden in docker-compose)
CMD ["celery", "-A", "config", "worker", "--loglevel=info"]