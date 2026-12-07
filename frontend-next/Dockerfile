# Frontend — Next.js 14 standalone build (Google Cloud JSON Extractor)
# Build: docker build -t json-extractor-frontend ./frontend-next
# Run:   docker run -p 3000:3000 -e API_BASE_URL=https://<backend-domain> json-extractor-frontend
# API_BASE_URL is read when the server starts (see next.config.mjs) —
# set it to the live backend URL in the hosting dashboard / compose file.
# NEXT_PUBLIC_API_URL stays empty: the browser uses same-origin rewrites.
FROM node:20-alpine AS deps
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci

FROM node:20-alpine AS builder
WORKDIR /app
COPY --from=deps /app/node_modules ./node_modules
COPY . .
# Build-time only; the runtime backend URL comes from API_BASE_URL.
RUN npm run build

FROM node:20-alpine AS runner
WORKDIR /app
ENV NODE_ENV=production
RUN addgroup --system --gid 1001 nodejs \
    && adduser --system --uid 1001 nextjs
COPY --from=builder /app/public ./public
COPY --from=builder --chown=nextjs:nodejs /app/.next/standalone ./
COPY --from=builder --chown=nextjs:nodejs /app/.next/static ./.next/static
USER nextjs
EXPOSE 3000
ENV PORT=3000
CMD ["node", "server.js"]
