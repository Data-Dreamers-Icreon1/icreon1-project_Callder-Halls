# The Calder Hollis prototype in a container: the React pages and the service behind them, on this computer only.
#
#   docker compose up --build        then open http://127.0.0.1:8760 (sign in as daniel, passcode daniel-2026)
#
# What is in the image: the program, its settings (config/), the synthetic data (data/), the saved AI answers
# (ai_answers/) and the built pages (web/dist). What is not: any key, the account list (it is built on the first
# start), and anything a person writes (notes, the record, added files): those live in the volume /data and are kept
# when the container is replaced. docs/docker.md says how to run it, and which settings may be changed at run time.
ARG BASE=python:3.13-slim
FROM ${BASE}

# The AI providers' packages (requirements-ai.txt) only with WITH_AI=1, as start.sh adds them only when there is a key
# file. Without them the saved AI answers and "AI off" work; a live call cannot. They bring httpx2 with them (it comes
# with the Anthropic package), which nobody on the project has checked yet (the build plan).
ARG WITH_AI=0

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    CALDER_DATA_DIR=/data \
    CALDER_PARTNER_OUT=/data/Calder-Hollis-Partner-View.html \
    CALDER_BUILD_AI=saved \
    CALDER_AI_LIVE=off

WORKDIR /app

# The packages first, so a change to the program does not download them again.
COPY requirements.txt requirements-ai.txt ./
RUN if [ "$WITH_AI" = "1" ]; then pip install -r requirements.txt -r requirements-ai.txt; else pip install -r requirements.txt; fi

COPY . .

# A person of its own, who may write to /data only; the program and its settings stay as they were built.
RUN useradd --create-home --uid 10001 calder \
    && mkdir -p /data \
    && chown calder /data
USER calder
VOLUME ["/data"]
EXPOSE 8760

# Ready when the service answers its health check (it needs no sign-in). The first start builds the account list.
HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
    CMD ["python", "-c", "import sys, urllib.request; sys.exit(0 if urllib.request.urlopen('http://127.0.0.1:8760/api/health', timeout=4).status == 200 else 1)"]

ENTRYPOINT ["sh", "/app/docker/start.sh"]
