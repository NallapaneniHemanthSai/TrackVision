# syntax=docker/dockerfile:1

# ----------------------------- builder -----------------------------
FROM python:3.12-slim AS builder

# CPU-only PyTorch by default so the image stays small and needs no GPU.
# Build a CUDA image by overriding, e.g.:
#   docker build --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cu124 .
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

WORKDIR /app
COPY requirements.txt .
RUN pip install --upgrade pip \
    && pip install "torch~=2.12.1" "torchvision~=0.27.1" --index-url ${TORCH_INDEX_URL} \
    && pip install -r requirements.txt

# ----------------------------- runtime -----------------------------
FROM python:3.12-slim AS runtime

# OpenCV needs libGL + glib present even for headless (no-GUI) decoding.
RUN apt-get update \
    && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Model weights and uploads live under /data so they can be mounted as volumes
# and survive container restarts (weights download once; uploads persist).
ENV PATH="/opt/venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    TRACKVISION_DEVICE=cpu \
    TRACKVISION_WEIGHTS_PATH=/data/weights/yolov5su.pt \
    TRACKVISION_UPLOADS_DIR=/data/uploads

COPY --from=builder /opt/venv /opt/venv

WORKDIR /app
COPY . /app

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
