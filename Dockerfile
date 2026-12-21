# Stage 1: build the React page (web/) into static files
FROM node:22-slim AS web
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/ ./
RUN npm run build                      # -> /web/dist

# Stage 2: the API, which also serves the page
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt --extra-index-url https://download.pytorch.org/whl/cpu
COPY api/ api/
COPY models/ models/
COPY search/ search/
COPY eval/ eval/
COPY --from=web /web/dist web/dist
# The model cache folder must exist and belong to app, so a new named volume mounted there is writable
RUN useradd --create-home app && mkdir -p /home/app/.cache/huggingface && chown -R app:app /home/app/.cache
USER app
ENV HF_HOME=/home/app/.cache/huggingface
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/healthz')"
# --no-access-log: uvicorn's own access log prints raw URLs, which would bypass the guardrail's redaction
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-access-log"]
