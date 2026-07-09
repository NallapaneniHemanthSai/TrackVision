import { useEffect, useRef, useState } from "react"

import type { CountsOut } from "@/types/tracking"
import type { StreamStatus } from "./useTrackingStream"

export interface MetricSample {
  t: number
  fps: number
  activeTracks: number
  lineIn: number
  lineOut: number
}

// Rolling window kept for the charts (last 60s), with a hard cap so a very high
// frame rate can't grow the buffer without bound.
export const METRICS_WINDOW_MS = 60_000
const HARD_CAP = 2000

/**
 * Accumulates one sample per streamed frame into an in-memory ring buffer,
 * trimmed to the last {@link METRICS_WINDOW_MS}. Resets when a new session
 * starts. Everything is derived from data already delivered over the
 * WebSocket, so this needs no backend support.
 */
export function useSessionMetrics(
  frameId: number,
  fps: number,
  counts: CountsOut | null,
  status: StreamStatus,
): MetricSample[] {
  const [samples, setSamples] = useState<MetricSample[]>([])
  const lastFrameRef = useRef(0)
  const prevStatusRef = useRef<StreamStatus>(status)

  // Clear history when a fresh session begins.
  useEffect(() => {
    if (status === "connecting" && prevStatusRef.current !== "connecting") {
      setSamples([])
      lastFrameRef.current = 0
    }
    prevStatusRef.current = status
  }, [status])

  // Append once per new frame (fps/counts arrive paired with frameId).
  useEffect(() => {
    if (frameId <= 0 || frameId === lastFrameRef.current) return
    lastFrameRef.current = frameId
    const sample: MetricSample = {
      t: Date.now(),
      fps,
      activeTracks: counts?.active_tracks ?? 0,
      lineIn: counts?.line_in ?? 0,
      lineOut: counts?.line_out ?? 0,
    }
    setSamples((prev) => {
      const cutoff = sample.t - METRICS_WINDOW_MS
      const next = [...prev, sample].filter((s) => s.t >= cutoff)
      return next.length > HARD_CAP ? next.slice(next.length - HARD_CAP) : next
    })
    // fps/counts are read from the same render that advanced frameId.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [frameId])

  return samples
}
