# TrackVision — Frontend

React + Vite + TypeScript dashboard for the TrackVision tracking backend. It
opens a WebSocket to the backend, renders the annotated video frames it streams
back, and shows live analytics (FPS, per-class counts, line-crossing IN/OUT,
speed/direction) with runtime-configurable detection settings.

See the [root README](../README.md) for the full architecture, the backend, and
Docker usage.

## Stack

- React 19 + TypeScript, built with Vite 8
- Tailwind CSS 4 + Radix UI primitives (shadcn-style components)
- TanStack React Query (REST) + a custom WebSocket hook (`useTrackingStream`)
- oxlint (lint), Vitest + Testing Library (unit tests)

## Development

```bash
npm install
npm run dev       # Vite dev server on http://localhost:5173
```

The dev server expects the backend on `http://localhost:8000`. Point it
elsewhere by creating `.env` from `.env.example`:

```
VITE_API_BASE_URL=http://localhost:8000
```

The WebSocket URL is derived from `VITE_API_BASE_URL` (`http` → `ws`).

## Scripts

| Command | What it does |
| --- | --- |
| `npm run dev` | Vite dev server with HMR |
| `npm run build` | Type-check (`tsc -b`) then production build to `dist/` |
| `npm run typecheck` | Type-check only |
| `npm run lint` | oxlint |
| `npm run test` | Vitest (run once) |
| `npm run test:watch` | Vitest in watch mode |
| `npm run preview` | Serve the production build locally |

## Structure

```
src/
  api/            axios client + React Query hooks (health, config, videos)
  components/
    dashboard/    Header, VideoPanel, StatsPanel, ControlsPanel
    ui/           shadcn-style primitives (button, card, slider, select, ...)
  hooks/          useTrackingStream — WebSocket lifecycle + stream state
  pages/          Dashboard
  types/          shared TS types mirroring the backend payloads
```

## Tests

`src/hooks/useTrackingStream.test.ts` drives the hook against a fake WebSocket
to verify the connect → start → frame → error → stop lifecycle. Run with
`npm run test`.

## Production build / Docker

`npm run build` emits static assets to `dist/`. In Docker these are served by
nginx (see `Dockerfile` + `nginx.conf`); `VITE_API_BASE_URL` is baked in at
build time via a build arg. See the root README's Docker section.
