# Three stages: install dependencies, build, then a small runner holding only the standalone
# output. No build args and no secrets: API_INTERNAL_URL is read at run time by the API proxy
# Route Handler, so the same image works with any API address.

# --- deps: install exactly what package-lock.json says (Linux builds of the native packages) ---
FROM node:24-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

# --- build: `next build` with output: "standalone" (next.config.ts) ---
FROM node:24-alpine AS build
WORKDIR /app
ENV NEXT_TELEMETRY_DISABLED=1
COPY --from=deps /app/node_modules ./node_modules
COPY . .
RUN npm run build

# --- runner: server.js + the node_modules it traces, plus the static assets it doesn't include ---
FROM node:24-alpine AS runner
WORKDIR /app
# HOSTNAME=0.0.0.0, or the server listens only on the container's own hostname.
ENV NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    PORT=3000 \
    HOSTNAME=0.0.0.0

# The image's built-in non-root `node` user owns the files (as in Next's own example), so the
# server can write its .next/cache.
COPY --from=build --chown=node:node /app/.next/standalone ./
COPY --from=build --chown=node:node /app/.next/static ./.next/static
USER node

EXPOSE 3000
CMD ["node", "server.js"]
