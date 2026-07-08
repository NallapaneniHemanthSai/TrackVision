# TrackVision

Real-time multi-object detection and tracking prototype: YOLOv5 (Ultralytics) +
DeepSORT, streamed live to a React dashboard over WebSocket.

This is **phase 1** of a larger surveillance-platform spec. It is a genuinely
working end-to-end slice (no stubbed code) covering detection, tracking and a
live dashboard. Persistence, auth, alerts, reports and deployment are
explicitly out of scope for now -- see [Roadmap](#roadmap).

## Architecture

```
Browser (React + Vite dashboard)
   │  WebSocket ws://localhost:8000/ws/stream    REST /api/videos, /api/config, /api/health
   ▼
FastAPI backend
   └─ per-connection loop:
        VideoSource.read()            webcam / uploaded file / RTSP / synthetic demo feed
        YoloDetector.detect()         Ultralytics YOLOv5 (yolov5su.pt), configurable conf/IoU/classes
        DeepSortTracker.update()      deep-sort-realtime: Kalman filter, Hungarian assignment,
                                      appearance re-ID, stable track IDs across occlusion
        analytics                    per-track speed/direction (px/s), line-crossing in/out counts,
                                      FPS, per-class counts, trajectory trails
        drawing                      boxes, IDs, trails, counting line burned into the JPEG
   → {frame_b64, tracks[], counts, fps} streamed back as JSON
```

## Project layout

```
backend/
  app/
    main.py                 FastAPI app, CORS, model warm-up on startup
    config.py                runtime settings (device, thresholds, paths)
    api/                     routes_stream.py (WebSocket), routes_videos.py, routes_config.py, routes_health.py
    detectors/yolo_detector.py
    trackers/base.py         Tracker protocol + get_tracker() factory (DeepSORT today,
                              ByteTrack/BoT-SORT can be added later without touching the pipeline)
    trackers/deepsort_tracker.py
    pipeline/video_source.py, tracking_pipeline.py, analytics.py
    utils/drawing.py, logging_config.py
  tests/                    pytest: analytics logic, detector load+inference, tracker ID persistence
frontend/
  src/components/dashboard/ Header, VideoPanel, StatsPanel, ControlsPanel
  src/hooks/useTrackingStream.ts   WebSocket client (start / update_config / stop)
  src/api/                  axios client + React Query hooks
models/weights/              yolov5su.pt (auto-downloaded on first run)
uploads/                     uploaded videos land here (filesystem-backed, no DB yet)
```

## Running it

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

First start downloads `yolov5su.pt` (~18MB) into `models/weights/`. Device is
auto-detected: CUDA > Apple MPS > CPU (override with `TRACKVISION_DEVICE` in
`backend/.env`, see `.env.example`).

Verify: `curl localhost:8000/api/health`

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Copy `frontend/.env.example` to `.env` if the
backend isn't on `localhost:8000`.

### Using the dashboard

- **Quick start**: click "Choose video file & track" and pick any video file
  (e.g. from Downloads) -- it uploads to the backend and tracking starts
  automatically.
- **Demo source**: synthetic moving shapes, useful for confirming the pipeline
  works with no camera/file access (no real detections expected on it).
- **Webcam**: requires the OS to grant camera permission to the process
  running uvicorn.
- **RTSP**: enter a stream URL (`rtsp://user:pass@host:554/...`).
- Confidence/IoU thresholds, the counting line position, max FPS and the
  detected class list can all be changed live -- edits while a session is
  streaming are hot-applied via `update_config` without reconnecting.

## Testing & CI

### Backend (pytest)

```bash
cd backend && source venv/bin/activate
pytest -v                 # everything, incl. the real YOLO model
pytest -m "not model" -v  # hermetic subset only (what CI runs)
```

Tests run against the real libraries -- no mocking of OpenCV/PyTorch/DeepSORT.
They split into two groups:

- **Hermetic** (default in CI): pure analytics, config-drift guards, REST API
  (`TestClient`, uploads redirected to a tmp dir), and the WebSocket
  validation/error paths (malformed start, missing `video_id`/`rtsp_url`) which
  are rejected before the detector is ever touched. Also the DeepSORT ID test,
  which uses the re-id weights bundled in the `deep-sort-realtime` package.
- **`@pytest.mark.model`**: tests that load the YOLO model (the detector
  inference smoke test and the full demo-stream WebSocket test). These download
  ~18MB of weights on first run, so they are excluded from CI via
  `-m "not model"` and run locally with a plain `pytest`.

### Frontend (Vitest + tooling)

```bash
cd frontend
npm run lint        # oxlint
npm run typecheck   # tsc -b
npm run build       # tsc -b && vite build
npm run test        # vitest run (useTrackingStream hook, fake WebSocket)
```

### Continuous integration

[`.github/workflows/ci.yml`](.github/workflows/ci.yml) runs on every push to
`main` and every pull request, in two parallel jobs:

- **backend** -- Python 3.12, installs a CPU-only PyTorch wheel, runs
  `pytest -m "not model"` (fast, no weight download, no GPU).
- **frontend** -- Node 20, runs `lint` -> `typecheck` -> `build` -> `test`.

**Not yet covered (deferred honestly):** a Playwright end-to-end smoke test of
the dashboard. It needs both servers running plus a browser download and a YOLO
weight download, which is flaky/slow in CI; the demo path is instead covered by
the backend WebSocket integration test (`test_websocket.py`, `model`-marked)
and the frontend hook unit tests. This lands in a later phase.

## Configuration

Default pipeline values (confidence, IoU, classes, counting-line position,
max FPS, tracker) have a **single source of truth** in
[`backend/app/defaults.py`](backend/app/defaults.py). `app/config.py` (process
Settings) and `app/schemas/stream.py` (the `PipelineConfig` wire model) both
import from it, and the frontend seeds its controls from the backend at runtime
via `GET /api/config` -- so there is no second place to edit. `test_config.py`
fails if these ever drift apart again.

### Backend environment variables

All backend settings are overridable via environment variables (or a
`backend/.env` file, see `backend/.env.example`) using the `TRACKVISION_`
prefix. All are optional; the defaults below are computed if unset.

| Variable | Default | Description |
| --- | --- | --- |
| `TRACKVISION_DEVICE` | auto (`cuda` > `mps` > `cpu`) | Inference device |
| `TRACKVISION_TRACKER_NAME` | `deepsort` | Tracker (only `deepsort` today) |
| `TRACKVISION_DEFAULT_CONFIDENCE` | `0.35` | Detection confidence threshold |
| `TRACKVISION_DEFAULT_IOU` | `0.45` | NMS IoU threshold |
| `TRACKVISION_DEFAULT_MAX_FPS` | `20` | Stream FPS ceiling (throttle) |
| `TRACKVISION_DEFAULT_LINE_Y_FRACTION` | `0.5` | Counting line position (0=top, 1=bottom) |
| `TRACKVISION_DEFAULT_CLASSES` | `["person","bicycle","car","motorcycle","bus","truck"]` | Detected COCO classes (JSON list) |
| `TRACKVISION_TRAIL_LENGTH` | `30` | Trajectory trail length (frames) |
| `TRACKVISION_WEIGHTS_PATH` | `models/weights/yolov5su.pt` | YOLO weights file |
| `TRACKVISION_UPLOADS_DIR` | `uploads/` | Uploaded-video directory |
| `TRACKVISION_CORS_ORIGINS` | `["http://localhost:5173","http://127.0.0.1:5173"]` | Allowed CORS origins (JSON list) |

### Frontend environment variables

Set in `frontend/.env` (see `frontend/.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL; the WebSocket URL is derived from it (`http`→`ws`) |

## What's real vs. what's deferred

**Working today**: live detection + tracking from webcam/upload/RTSP/demo,
stable track IDs across occlusion, per-track speed (px/s) and direction,
trajectory trails, line-crossing in/out counting, per-class counts, FPS,
average detection confidence, runtime-configurable thresholds/classes/tracker
device, video upload & listing.

**Known simplifications**:
- Speed/direction are in pixel-space, not real-world units -- no camera
  calibration exists yet to convert px/s to km/h etc.
- "Unique objects seen" is a cumulative count of distinct track IDs, not a
  ground-truth object count (an object that loses tracking and gets
  re-detected can count twice).
- Only COCO classes YOLOv5 already knows (person, car, bus, truck,
  motorcycle, bicycle, etc.) are detected. Helmet/fire/smoke/face detection
  need custom-trained weights that don't exist yet.

## Roadmap

Deferred by design for this iteration, not stubbed or faked:

- **Persistence**: PostgreSQL for cameras/videos/tracking events/alerts/history
  (currently filesystem-backed, no DB).
- **Auth**: JWT + refresh tokens, role-based access (Admin/Security
  Officer/Operator/Viewer).
- **Alerts**: restricted-area entry, abandoned object, loitering, illegal
  parking, crowd-density threshold, camera-disconnect -- with
  email/popup/log delivery.
- **Reports**: PDF/CSV/Excel, daily/weekly/monthly.
- **Heatmaps**: movement/crowd-density/footfall/vehicle-density, stored as images.
- **Additional trackers**: ByteTrack/BoT-SORT (the `get_tracker()` factory in
  `backend/app/trackers/base.py` is already shaped for this).
- **Docker/CI/CD**: containerization, GitHub Actions, Nginx, deployment scripts.
- **Historical playback**, multi-camera concurrent sessions, tracking-accuracy
  metrics (need a labeled evaluation dataset to be meaningful).
