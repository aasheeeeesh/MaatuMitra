# bookworm (glibc 2.36): the ctc-beam-decoder wheel needs glibc >= 2.35
FROM python:3.11-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 \
    MAATUMITRA_DATA_DIR=/data MAATUMITRA_MODEL_DIR=/data/model

WORKDIR /app
COPY server/requirements.txt .
RUN pip install -r requirements.txt

COPY server/ .
RUN useradd --create-home app && mkdir -p /data && chown app /data
USER app

EXPOSE 3000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "3000"]
