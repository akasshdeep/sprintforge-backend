FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    SPRINTFORGE_HOST=0.0.0.0 \
    SPRINTFORGE_PORT=8080 \
    SPRINTFORGE_DB=/app/data/sprintforge.db

WORKDIR /app
RUN useradd --create-home --uid 10001 sprintforge && mkdir -p /app/data && chown -R sprintforge:sprintforge /app
COPY --chown=sprintforge:sprintforge . /app
USER sprintforge

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s --start-period=5s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"

CMD ["python", "-m", "sprintforge"]

