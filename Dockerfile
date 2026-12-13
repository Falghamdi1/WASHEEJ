# WASHEEJ platform, SYNTHETIC demo. Built and run from a clean clone on 13 Dec 2026 (Docker 29.10.1); smoke test passed (docs/platform/03_Setup_and_Operations.md).
FROM node:22-slim AS web
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm ci
COPY web/ ./
RUN npm run build

FROM python:3.11-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
COPY pyproject.toml README.md ./
COPY washeej/ washeej/
COPY eval/ eval/
COPY data/team/ data/team/
COPY data/original/ data/original/
COPY --from=web /web/dist web/dist
RUN pip install --no-cache-dir -e ".[platform]"
# the demo dataset (synthetic), built from the approved team workbook in the repository
RUN python -m washeej.team.load
RUN useradd --system --no-create-home washeej && chown -R washeej /app/data
USER washeej
EXPOSE 8600
CMD ["uvicorn", "washeej.api.server:app", "--host", "0.0.0.0", "--port", "8600"]
