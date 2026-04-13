# xtts-wyoming — Universal Docker image
# Supports NVIDIA GPU (CUDA) and CPU-only (NAS, ARM, x86)
#
# Build for CPU/NAS:
#   docker build --target cpu -t xtts-wyoming .
#
# Build for NVIDIA GPU:
#   docker build --target cuda -t xtts-wyoming-cuda .
#
# Apple Silicon users: don't use Docker — see README for native setup.

# ─── CPU / NAS base ───────────────────────────────────────────────────────────
FROM python:3.11-slim AS cpu

WORKDIR /app

# System dependencies
RUN apt-get update && apt-get install -y --no-install-recommends \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/*

# Python dependencies — CPU torch first to avoid pulling CUDA wheels
RUN pip install --no-cache-dir \
    torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cpu

RUN pip install --no-cache-dir \
    TTS \
    "transformers==4.47.1" \
    wyoming \
    zeroconf \
    numpy

# Copy project files
COPY server.py .
COPY scripts/ ./scripts/
COPY voices/ ./voices/

# Pre-download the XTTS model at build time (optional — comment out to download at runtime)
# RUN python3 -c "from TTS.api import TTS; TTS('tts_models/multilingual/multi-dataset/xtts_v2')" || true

ENV XTTS_PORT=10200
ENV XTTS_LANGUAGE=en
ENV XTTS_DEVICE=cpu

EXPOSE 10200

CMD ["python3", "server.py"]


# ─── NVIDIA CUDA base ──────────────────────────────────────────────────────────
FROM nvidia/cuda:11.8.0-cudnn8-runtime-ubuntu22.04 AS cuda

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3.11 \
    python3.11-pip \
    python3.11-dev \
    ffmpeg \
    git \
    && rm -rf /var/lib/apt/lists/* \
    && ln -s /usr/bin/python3.11 /usr/bin/python3 \
    && ln -s /usr/bin/pip3 /usr/bin/pip

RUN pip install --no-cache-dir \
    torch==2.1.2 torchaudio==2.1.2 --index-url https://download.pytorch.org/whl/cu118

RUN pip install --no-cache-dir \
    TTS \
    "transformers==4.47.1" \
    wyoming \
    zeroconf \
    numpy

COPY server.py .
COPY scripts/ ./scripts/
COPY voices/ ./voices/

ENV XTTS_PORT=10200
ENV XTTS_LANGUAGE=en
ENV XTTS_DEVICE=auto

EXPOSE 10200

CMD ["python3", "server.py"]
