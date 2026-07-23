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

## Annotations & the normalized coordinate system

Overlay shapes (the counting line, and polygon zones coming with Phase 3
alerts) are **annotations**: a generic `{ id, type, name, color, visible,
points[], metadata }` model where `type` is `line` (2 points) or `polygon`
(3+ points). Points are always stored in **normalized [0, 1] coordinates**, so a
shape is independent of frame/display resolution and survives window resizes and
camera-resolution changes.

Nothing stores pixels. Conversion happens only at the edges through dedicated,
unit-tested geometry modules:

- **Frontend** ([`src/lib/geometry.ts`](frontend/src/lib/geometry.ts)):
  `normalizePoint` / `denormalizePoint` / `scaleLine`, hit-testing
  (`distanceToSegment`, `hitTestLine`, `hitTestEndpoint`), `pointInPolygon`,
  `lineIntersection`, `polygonBounds`, and `screenToNormalized` (letterbox-aware
  pointer → normalized mapping). React components never inline geometry.
- **Backend** ([`app/pipeline/geometry.py`](backend/app/pipeline/geometry.py)):
  `denormalize`, `segment_side`, `segments_intersect`, `line_intersection`,
  `point_in_polygon`, `polygon_bounds`.

The pipeline denormalizes the counting line per frame and counts a crossing when
a track's movement segment actually intersects the line segment (direction from
which side it ends on) -- so an angled or partial line counts correctly, not
just its infinite extension. Polygon zones already exist in the domain model and
`point_in_polygon` is ready, so Phase 3 alert rules (enter/leave zone, loiter)
reuse this layer without changes. See the annotation model in
[`app/schemas/annotations.py`](backend/app/schemas/annotations.py) and
[`src/types/annotations.ts`](frontend/src/types/annotations.ts).

The counting line stays backwards compatible: when a config omits
`counting_line`, the pipeline falls back to a full-width horizontal line at
`line_y_fraction`.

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

## Quick start with Docker

The whole stack builds and runs with one command:

```bash
docker compose up --build
```

- Frontend (nginx-served): http://localhost:8080
- Backend (FastAPI): http://localhost:8000

The compose file mounts your local `models/weights/` into the backend so the
YOLO weights are reused (or downloaded once, then cached) and mounts a named
volume for uploads. An optional Postgres service is wired up but **not yet used
by the backend** (it's a placeholder for the Phase 2 persistence work); start it
with `docker compose --profile db up`.

CPU-only PyTorch is used by default. To build a CUDA image, override the build
arg: `docker build --build-arg TORCH_INDEX_URL=https://download.pytorch.org/whl/cu124 ./backend`.

## Running it locally (without Docker)

### Backend

```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt      # or requirements-dev.txt for ruff+mypy too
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
- **RTSP**: enter a stream URL (`rtsp://user:pass@host:554/...`) and click
  **Test connection** to validate it's reachable before starting a session --
  a bounded-time probe (`POST /api/rtsp/test`, see [API](#api)) that opens the
  stream and reads one frame, independent of `/ws/stream`.
- Confidence/IoU thresholds, max FPS, the detected class list, JPEG quality and
  inference scale can all be changed live -- edits while a session is streaming
  are debounced (~400ms) and hot-applied via `update_config` without
  reconnecting.
- The **counting line** is an interactive overlay drawn directly on the video:
  drag either cyan endpoint to reangle it, or drag the line body to move it. It
  can be any orientation (not just horizontal), scales with any resolution, and
  survives window/camera-resolution changes. Line edits are debounced and
  hot-applied like the other controls.
- **JPEG quality** trades stream bandwidth against clarity. **Inference scale**
  runs detection on a downscaled frame (boxes mapped back to full resolution)
  to cut CPU/GPU cost on large feeds; tracking and the displayed frame stay
  full-res.
- The **Active tracks** table lists each tracked object (ID, class, confidence,
  pixel speed and direction) from the live `tracks[]` stream.
- The **Session analytics** panel charts the last 60s of FPS and active-object
  count (client-side ring buffer) and computes line crossings/min; the current
  window can be exported as **CSV or JSON**.
- If the WebSocket drops unexpectedly, the dashboard **auto-reconnects** with
  exponential backoff and shows a "Reconnecting…" status; a user Stop or an
  application error (bad source, rate limit) does not reconnect.
- The **Tracker** selector is read-only for now (only DeepSORT); it reflects the
  backend's `GET /api/config`.
- **Toast notifications** surface connection loss / reconnect / stream errors
  and video upload success/failure -- events you'd otherwise miss if the tab
  isn't focused on the video panel. Implemented as a small hand-rolled store
  (`src/hooks/useToast.ts`) + `<Toaster/>`, not a library.
- **Loading skeletons**: the device/tracker badges (header) and the read-only
  tracker selector show pulsing placeholders while their `GET /api/health` /
  `GET /api/config` requests are in flight, instead of blank space.
- **Layout** progressively widens: a single stacked column on phones, video +
  controls side by side from tablet width up (`md`, 768px, roughly 50/50), and
  a wider video/analytics column against a narrower controls column on desktop
  (`lg`, 1024px+). The header badge row wraps instead of overflowing on
  narrow screens.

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
  `ruff check` -> `mypy` -> `pytest -m "not model"` (fast, no weight download,
  no GPU).
- **frontend** -- Node 20, runs `lint` -> `typecheck` -> `build` -> `test`.

**Not yet covered (deferred honestly):** a Playwright end-to-end smoke test of
the dashboard. It needs both servers running plus a browser download and a YOLO
weight download, which is flaky/slow in CI; the demo path is instead covered by
the backend WebSocket integration test (`test_websocket.py`, `model`-marked)
and the frontend hook unit tests. This lands in a later phase.

## Developer workflow

A root `Makefile` wraps the common tasks (run `make help` for the full list):

| Command | What it does |
| --- | --- |
| `make install` | Backend venv + dev deps (`requirements-dev.txt`) + `npm install` |
| `make dev` | Run backend (:8000) and frontend (:5173) together with hot reload |
| `make dev-backend` / `make dev-frontend` | Run one side only |
| `make test` | Backend `pytest` (full) + frontend `vitest` |
| `make lint` | `ruff check` (backend) + `oxlint` (frontend) |
| `make format` | `ruff format` + import fixes (backend) |
| `make typecheck` | `mypy` (backend) + `tsc -b` (frontend) |
| `make docker-build` / `make docker-up` / `make docker-down` | Docker stack |

**Backend linting & typing.** Ruff (config in `backend/pyproject.toml`) lints
the whole backend with a conservative rule set (`E`, `F`, `W`, `I`). mypy is
applied gradually -- only to `app/api`, `app/schemas`, `app/pipeline/analytics.py`
and `app/defaults.py` for now -- using the pydantic plugin and
`follow_imports = silent` so the not-yet-typed CV/ML modules don't error. Both
run from the backend venv (`pip install -r requirements-dev.txt`).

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
| `TRACKVISION_MAX_UPLOAD_BYTES` | `524288000` (500 MB) | Max accepted upload size (413 above this) |
| `TRACKVISION_UPLOAD_RATE_MAX` | `20` | Max uploads per window per client IP (429 above) |
| `TRACKVISION_UPLOAD_RATE_WINDOW_S` | `60` | Upload rate-limit window (seconds) |
| `TRACKVISION_WS_RATE_MAX` | `30` | Max `/ws/stream` connects per window per IP (close 1013 above) |
| `TRACKVISION_WS_RATE_WINDOW_S` | `60` | WebSocket rate-limit window (seconds) |
| `TRACKVISION_RTSP_TEST_TIMEOUT_S` | `5.0` | Max time `/api/rtsp/test` waits for a connect+read |
| `TRACKVISION_RTSP_TEST_RATE_MAX` | `10` | Max connection tests per window per client IP |
| `TRACKVISION_RTSP_TEST_RATE_WINDOW_S` | `60` | RTSP-test rate-limit window (seconds) |

### Frontend environment variables

Set in `frontend/.env` (see `frontend/.env.example`):

| Variable | Default | Description |
| --- | --- | --- |
| `VITE_API_BASE_URL` | `http://localhost:8000` | Backend base URL; the WebSocket URL is derived from it (`http`→`ws`) |

## API

Interactive OpenAPI/Swagger docs are served at `http://localhost:8000/docs`.

| Method | Path | Notes |
| --- | --- | --- |
| GET | `/api/health` | Status, active device, tracker |
| GET | `/api/config` | Read-only default pipeline config (derived from settings) |
| POST | `/api/videos` | Upload a video (multipart). 400 bad type, 413 over size limit, 429 rate-limited |
| GET | `/api/videos` | List uploaded videos |
| DELETE | `/api/videos/{video_id}` | Delete a video. 400 invalid id, 404 not found, 204 on success |
| POST | `/api/rtsp/test` | Test RTSP connectivity (opens the stream, reads one frame). Always `200 {ok, message, width?, height?, fps?}`, even on failure/rate-limit -- never a 4xx, so the frontend renders every outcome the same way |
| WS | `/ws/stream` | Live tracking. Rate-limited on connect (close 1013); malformed control messages return a structured `error` without dropping the stream |

Uploaded `video_id`s are validated as 32-char lowercase hex before any
filesystem access, so a crafted id cannot escape the uploads directory.

`/api/rtsp/test` lets a client direct the server to connect to an
arbitrary URL it supplies -- an SSRF shape worth naming explicitly. This is
not a new capability: `/ws/stream`'s `rtsp` source kind already lets any
client do the same thing to start a real session. There is no authentication
in front of either yet (Phase 2); when auth lands both need to be gated
identically. The endpoint is rate-limited and timeout-bounded (see the
`TRACKVISION_RTSP_TEST_*` variables above), though the timeout only bounds how
long the *caller* waits -- Python cannot forcibly cancel the underlying native
OpenCV/FFMPEG call, so a pathological target can still leave a worker thread
blocked. Acceptable for this low-volume, rate-limited endpoint; see
`backend/app/pipeline/rtsp_probe.py`.

## What's real vs. what's deferred

**Working today**: live detection + tracking from webcam/upload/RTSP/demo,
stable track IDs across occlusion, per-track speed (px/s) and direction,
trajectory trails, line-crossing in/out counting, per-class counts, FPS,
average detection confidence, runtime-configurable thresholds/classes/tracker
device, video upload / listing / deletion, a live per-track table, debounced
live config updates, WebSocket auto-reconnect with backoff, streaming
performance controls (JPEG quality + downscaled inference), last-60s analytics
charts with CSV/JSON export, an interactive draggable counting line built on
a normalized annotation model (with polygon-zone foundations for Phase 3),
toast notifications for connection/upload events, and an RTSP connectivity
test endpoint.

**Known simplifications**:
- Speed/direction are in pixel-space, not real-world units -- no camera
  calibration exists yet to convert px/s to km/h etc.
- "Unique objects seen" is a cumulative count of distinct track IDs, not a
  ground-truth object count (an object that loses tracking and gets
  re-detected can count twice).
- Only COCO classes YOLOv5 already knows (person, car, bus, truck,
  motorcycle, bicycle, etc.) are detected. Helmet/fire/smoke/face detection
  need custom-trained weights that don't exist yet.

## Troubleshooting

**Webcam: "Could not open video source: 0".** This is the OS camera-permission
gate, not a bug. On macOS, grant access under *System Settings → Privacy &
Security → Camera* to whichever app runs uvicorn (Terminal, iTerm, VS Code),
then restart the backend from that app. The backend already retries for a few
seconds to allow for the async permission dialog. A webcam is a host device, so
the **Docker** backend cannot see it -- use webcam mode with the local (non-Docker)
backend; upload/RTSP/demo work in Docker.

**Device selection (CUDA / Apple MPS / CPU).** The backend auto-detects in the
order CUDA → MPS → CPU. Check the active device at `GET /api/health`. Force one
with `TRACKVISION_DEVICE=cpu|mps|cuda`. The Docker image is CPU-only by default
(no GPU passthrough configured); MPS is macOS-host only and not available inside
Linux containers.

**Model download.** On first run Ultralytics downloads `yolov5su.pt` (~18MB)
into `models/weights/` -- this needs internet once. In Docker that directory is
bind-mounted from the host, so an already-downloaded file is reused and no
download happens. Air-gapped? Place the weights file there manually (or set
`TRACKVISION_WEIGHTS_PATH`).

**RTSP streams.** Put credentials in the URL:
`rtsp://user:password@host:554/stream`. Use the dashboard's **Test connection**
button first -- it gives a fast, isolated pass/fail without spinning up a full
session. If it still won't connect: verify the URL in a player like VLC first,
prefer TCP transport for flaky networks, and note the backend never logs the
URL/credentials. Latency/stutter usually means the source
FPS exceeds what inference keeps up with -- lower `max_fps` in the dashboard.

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
- **Historical playback**, multi-camera concurrent sessions, tracking-accuracy
  metrics (need a labeled evaluation dataset to be meaningful).

Already done (see [Testing & CI](#testing--ci), [Quick start with
Docker](#quick-start-with-docker)): Docker/Docker Compose, GitHub Actions CI,
Ruff/mypy, a Makefile-based dev workflow, and the interactive counting line +
polygon-zone data model above.
