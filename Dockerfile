FROM python:3.12-slim-trixie AS build

COPY requirements-api.txt /tmp/requirements-api.txt
RUN python -m pip install --no-cache-dir --target=/opt/runtime -r /tmp/requirements-api.txt

FROM python:3.12-slim-trixie

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/opt/runtime

WORKDIR /app

RUN apt-get update && apt-get upgrade -y \
    && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && python -m pip uninstall -y pip \
    && addgroup --system appuser && adduser --system --ingroup appuser appuser

COPY --from=build /opt/runtime /opt/runtime

COPY api/ ./api/
COPY docs/features.json ./docs/features.json
COPY params.yaml ./params.yaml

RUN mkdir -p /app/logs /app/models && chown -R appuser:appuser /app

USER appuser

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
