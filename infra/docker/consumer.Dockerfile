FROM python:3.11-slim

WORKDIR /workspace

ARG CONSUMER_MODULE=services/booking_service/main.py
ENV CONSUMER_MODULE=${CONSUMER_MODULE}
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

COPY services/api-gateway/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir -r /tmp/requirements.txt

COPY packages /workspace/packages
COPY database /workspace/database
COPY services /workspace/services

ENV PYTHONPATH=/workspace:/workspace/packages/shared

CMD ["sh", "-c", "python ${CONSUMER_MODULE}"]
