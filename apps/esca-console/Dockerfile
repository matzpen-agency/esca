# Stage 1: Build
FROM node:24-alpine AS builder

# Install system dependencies (including build tools for native modules)
RUN apk add --no-cache libc6-compat alpine-sdk

WORKDIR /app

# Enable corepack and use the pnpm version from package.json
RUN corepack enable && corepack prepare pnpm@10.24.0 --activate

# Increase network timeout and retries for pnpm to handle unstable connections
RUN pnpm config set network-timeout 300000 && \
    pnpm config set fetch-retries 5 && \
    pnpm config set fetch-retry-mintimeout 20000 && \
    pnpm config set fetch-retry-maxtimeout 120000

# Copy the entire source code (necessary for full workspace context)
COPY . .

# Install dependencies for the whole workspace
RUN pnpm install --no-frozen-lockfile

# Build the console application using pnpm filter to ensure correct workspace resolution
# VITE_API_URL defaults to /api for the proxy configuration
ARG VITE_API_URL=/api
ENV VITE_API_URL=${VITE_API_URL}

RUN pnpm --filter esca-console build

# Stage 2: Serve
FROM nginxinc/nginx-unprivileged:1.27-alpine

# Copy built assets from builder stage
COPY --from=builder /app/apps/esca-console/dist /usr/share/nginx/html

# Exposure port for unprivileged nginx
EXPOSE 7080

# The default.conf.template should be mounted to /etc/nginx/templates/default.conf.template
# The nginx image entrypoint will run envsubst on it and put the result in /etc/nginx/conf.d/default.conf

CMD ["nginx", "-g", "daemon off;"]
