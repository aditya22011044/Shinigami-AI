# AIGuard backend image (CPU-only, for Render / any Docker host).
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    MODEL_DEVICE=cpu

WORKDIR /app

# System libraries required by OpenCV (headless), Pillow, ReportLab, c2pa-python
# and ffmpeg/ffprobe (richer video metadata; OpenCV fallback used when absent).
RUN apt-get update && apt-get install -y --no-install-recommends \
        libglib2.0-0 libgl1 libsm6 libxext6 libxrender1 libgomp1 curl ffmpeg \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./

# Install CPU-only PyTorch first so the CUDA wheels are never pulled in
# (keeps the image small and the RAM footprint low on a CPU host).
RUN pip install --upgrade pip \
    && pip install --index-url https://download.pytorch.org/whl/cpu torch torchvision \
    && pip install -r requirements.txt

COPY . .

EXPOSE 8000

# Render injects $PORT; default to 8000 when running the container directly.
CMD ["sh", "-c", "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
