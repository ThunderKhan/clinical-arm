FROM node:22-bookworm-slim AS frontend
WORKDIR /web
COPY web/package*.json ./
RUN npm ci
COPY web/index.html web/api-reference.html web/vite.config.js ./
COPY web/src ./src
COPY web/public ./public
RUN npm run build

FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 HF_HOME=/cache/huggingface
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home studio && mkdir -p /cache/huggingface && chown -R studio:studio /cache
COPY requirements*.txt ./
RUN pip install --no-cache-dir torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu \
    && pip install --no-cache-dir -r requirements.txt -r requirements-server.txt \
    && pip check
COPY src/clinical_arm ./src/clinical_arm
COPY scripts/step23_server.py ./scripts/
COPY --from=frontend /web/dist ./web/dist
USER studio
EXPOSE 3000
CMD ["python", "scripts/step23_server.py", "--docker"]
