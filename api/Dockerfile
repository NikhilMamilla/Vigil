# Build from the repository root: docker build -f api/Dockerfile -t vigil-api .
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PYTHONPATH=/srv/ml VIGIL_DB_URL=sqlite:////srv/data/vigil.db
# One payment is scored at a time, so extra math threads only compete for a small CPU share.
ENV OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
WORKDIR /srv/api

COPY api/requirements.txt .
COPY ml/requirements-serve.txt /srv/ml/
# xgboost-cpu is the same release without the GPU libraries, which are far larger than the rest of the image.
RUN sed -i 's/^xgboost==/xgboost-cpu==/' /srv/ml/requirements-serve.txt \
    && pip install --no-cache-dir -r requirements.txt -r /srv/ml/requirements-serve.txt

COPY contracts /srv/contracts
COPY ml/vigil_ml /srv/ml/vigil_ml
COPY ml/artifacts /srv/ml/artifacts
COPY api/app app
COPY api/seed seed
# The base image ships no bytecode, and compiling it on every start is slow on a small CPU share.
RUN python -m compileall -q -x site-packages /usr/local/lib/python3.11 /srv

RUN useradd --system vigil && mkdir /srv/data && chown vigil /srv/data
USER vigil

EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.main:create_app --factory --host 0.0.0.0 --port ${PORT:-8000}"]
