# Build from the repository root: docker build -f api/Dockerfile -t vigil-api .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 VIGIL_DB_URL=sqlite:////srv/data/vigil.db
WORKDIR /srv/api

COPY api/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY contracts /srv/contracts
COPY api/app app
COPY api/seed seed

RUN useradd --system vigil && mkdir /srv/data && chown vigil /srv/data
USER vigil

EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
