# Build from the repository root:  docker build -f backend/Dockerfile -t ustaad .
# Stage 1: build the React frontend. Stage 2: Python backend serving the API, /ws and the static build.

FROM node:24-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    PORT=8080 DB_PATH=/tmp/ustaad.db FRONTEND_DIST=/app/frontend/dist
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install -r requirements.txt
COPY backend/app ./app
COPY backend/data ./data
COPY docs /app/docs
COPY --from=web /web/dist /app/frontend/dist
# non-root user; the SQLite file lives in /tmp (Cloud Run's writable, in-memory filesystem)
RUN useradd --create-home --uid 10001 ustaad && chown -R ustaad /app
USER ustaad
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=10s \
  CMD python -c "import urllib.request,os;urllib.request.urlopen(f'http://127.0.0.1:{os.environ[\"PORT\"]}/healthz',timeout=2)"
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT} --proxy-headers --forwarded-allow-ips='*' --ws-max-size 1048576"]
