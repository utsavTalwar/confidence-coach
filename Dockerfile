# Stage 1: build wheels. Parselmouth has no prebuilt Linux ARM wheels
# (e.g. Docker on Apple Silicon), so it is compiled here when needed.
FROM python:3.12-slim AS build

ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN apt-get update \
 && apt-get install -y --no-install-recommends build-essential cmake ninja-build \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /src
COPY pyproject.toml README.md LICENSE ./
COPY confidence_coach ./confidence_coach
RUN pip wheel --wheel-dir /wheels .

# Stage 2: slim runtime image without compilers.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    COACH_HOST=0.0.0.0 \
    COACH_PORT=8765 \
    COACH_DATA_DIR=/data \
    HF_HOME=/data/models

COPY --from=build /wheels /wheels
RUN pip install --no-index --find-links /wheels confidence-coach \
 && rm -rf /wheels \
 && useradd --create-home coach \
 && mkdir -p /data && chown coach /data

USER coach
VOLUME ["/data"]
EXPOSE 8765
CMD ["confidence-coach", "--no-browser"]
