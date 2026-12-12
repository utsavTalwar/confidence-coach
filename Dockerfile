FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    COACH_HOST=0.0.0.0 \
    COACH_PORT=8765 \
    COACH_DATA_DIR=/data \
    HF_HOME=/data/models

WORKDIR /app
COPY pyproject.toml README.md LICENSE ./
COPY confidence_coach ./confidence_coach
RUN pip install . && useradd --create-home coach && mkdir -p /data && chown coach /data

USER coach
VOLUME ["/data"]
EXPOSE 8765
CMD ["confidence-coach", "--no-browser"]
