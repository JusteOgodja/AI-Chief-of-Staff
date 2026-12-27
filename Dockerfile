FROM node:22-bookworm-slim AS frontend
WORKDIR /build/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --ignore-scripts
COPY frontend/ ./
ENV VITE_PUBLIC_DEMO=true
RUN npm run build

FROM python:3.11-slim-bookworm
WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.txt constraints-py311.txt ./
RUN pip install --no-cache-dir -r requirements.txt && pip check
COPY backend/ backend/
COPY examples/dashboard/ examples/dashboard/
COPY benchmarks/esim-validation-v2/ benchmarks/esim-validation-v2/
COPY scripts/evaluate_esim_review_holdout.py scripts/evaluate_esim_benchmark.py scripts/
COPY --from=frontend /build/frontend/dist frontend/dist
RUN useradd --system --uid 10001 --no-create-home demo
USER 10001
EXPOSE 10000
CMD ["python", "-m", "backend.api.public_demo"]
