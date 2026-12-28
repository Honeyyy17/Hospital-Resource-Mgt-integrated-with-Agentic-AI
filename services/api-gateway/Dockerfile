FROM python:3.11-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app:/app/packages/shared:/app/services/api-gateway

COPY services/api-gateway/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY packages/shared /app/packages/shared
COPY database /app/database
COPY services/api-gateway /app/services/api-gateway
COPY alembic.ini /app/alembic.ini

EXPOSE 8000
CMD ["sh", "-c", "cd /app && alembic upgrade head && cd /app/services/api-gateway && exec uvicorn app.main:app --host 0.0.0.0 --port 8000"]
