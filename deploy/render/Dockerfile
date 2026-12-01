FROM node:22-bookworm-slim AS web
WORKDIR /build
COPY apps/web/package.json .
RUN npm install --no-audit --no-fund
COPY apps/web/ .
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_DATANEXUS_HOSTED_DEMO=true
RUN mkdir -p public && npm run build

FROM python:3.12-slim-bookworm
COPY --from=web /usr/local/bin/node /usr/local/bin/node
RUN useradd --create-home --uid 10001 demo
WORKDIR /app
COPY apps/api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY apps/api/*.py ./api/
COPY apps/api/migrations/ ./api/migrations/
COPY --from=web /build/.next/standalone ./web/
COPY --from=web /build/.next/static ./web/.next/static/
COPY --from=web /build/public ./web/public/
COPY deploy/render/start.py .
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 HOSTNAME=0.0.0.0 PORT=10000 \
    NODE_OPTIONS=--max-old-space-size=224 PYTHONDONTWRITEBYTECODE=1
USER demo
EXPOSE 10000
CMD ["python", "/app/start.py"]
