# Base image
FROM node:22-alpine

# Environment for pnpm
ENV PNPM_HOME="/pnpm"
ENV PATH="$PNPM_HOME:$PATH"

# Build argument
ARG APP_DIR=frontend

# Enable pnpm
RUN corepack enable && corepack prepare pnpm@10.14.0 --activate

# Working directory
WORKDIR /app

# Create cache directory with wide permissions
RUN mkdir -p /.cache && chmod -R 777 /.cache

# Copy package files for caching
COPY ${APP_DIR}/package.json ${APP_DIR}/pnpm-lock.yaml ./

# Install dependencies with cache
RUN --mount=type=cache,target=/pnpm/store \
    pnpm install --frozen-lockfile

# Copy project files
COPY ${APP_DIR}/ .

# Create .next directory with wide permissions
RUN mkdir -p /app/.next && chmod -R 777 /app/.next

# Expose port
EXPOSE 3000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD wget --no-verbose --tries=1 --spider http://localhost:3000 || exit 1

# Default command
CMD ["pnpm", "run", "dev"]