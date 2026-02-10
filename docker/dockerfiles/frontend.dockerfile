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
WORKDIR /frontend

# Copy package files for caching
COPY ${APP_DIR}/package.json ${APP_DIR}/pnpm-lock.yaml ./

# Install dependencies with cache
RUN --mount=type=cache,target=/pnpm/store \
    pnpm install --frozen-lockfile

# Copy project files
COPY ${APP_DIR}/ .

# Create non-root user (safe if group already exists)
RUN addgroup -S nodejs || true && \
    adduser -S -G nodejs nextjs || true && \
    chown -R nextjs:nodejs /frontend

# Switch to non-root user
USER nextjs

# Expose port
EXPOSE 3000

# Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=40s --retries=3 \
    CMD node -e "require('http').get('http://localhost:3000', (r) => {if (r.statusCode !== 200) throw new Error(r.statusCode)})"

# Default command
CMD ["pnpm", "run", "dev"]
