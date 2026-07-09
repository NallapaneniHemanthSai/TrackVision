import { renderHook } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { useSessionMetrics } from "./useSessionMetrics"
import type { StreamStatus } from "./useTrackingStream"
import type { CountsOut } from "@/types/tracking"

function counts(overrides: Partial<CountsOut> = {}): CountsOut {
  return { by_class: {}, active_tracks: 0, total_unique_tracks: 0, line_in: 0, line_out: 0, ...overrides }
}

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe("useSessionMetrics", () => {
  it("appends one sample per new frame", () => {
    const { result, rerender } = renderHook(
      ({ frameId, fps, c }) => useSessionMetrics(frameId, fps, c, "streaming"),
      { initialProps: { frameId: 1, fps: 10, c: counts({ active_tracks: 2 }) } },
    )
    expect(result.current).toHaveLength(1)
    expect(result.current[0].fps).toBe(10)
    expect(result.current[0].activeTracks).toBe(2)

    rerender({ frameId: 2, fps: 12, c: counts({ active_tracks: 3 }) })
    expect(result.current).toHaveLength(2)
    expect(result.current[1].activeTracks).toBe(3)
  })

  it("does not double-count the same frame id", () => {
    const { result, rerender } = renderHook(
      ({ frameId }) => useSessionMetrics(frameId, 10, counts(), "streaming"),
      { initialProps: { frameId: 1 } },
    )
    rerender({ frameId: 1 }) // same frame re-render
    expect(result.current).toHaveLength(1)
  })

  it("ignores the initial frameId 0", () => {
    const { result } = renderHook(() => useSessionMetrics(0, 0, counts(), "connecting"))
    expect(result.current).toHaveLength(0)
  })

  it("trims samples older than the 60s window", () => {
    const { result, rerender } = renderHook(
      ({ frameId }) => useSessionMetrics(frameId, 10, counts(), "streaming"),
      { initialProps: { frameId: 1 } },
    )
    expect(result.current).toHaveLength(1)
    vi.advanceTimersByTime(61_000) // push the first sample out of the window
    rerender({ frameId: 2 })
    expect(result.current).toHaveLength(1)
    expect(result.current[0].t).toBeGreaterThan(0)
  })

  it("resets history when a new session starts", () => {
    const { result, rerender } = renderHook(
      ({ frameId, status }: { frameId: number; status: StreamStatus }) =>
        useSessionMetrics(frameId, 10, counts(), status),
      { initialProps: { frameId: 3, status: "streaming" } },
    )
    expect(result.current).toHaveLength(1)
    rerender({ frameId: 3, status: "connecting" }) // new session begins
    expect(result.current).toHaveLength(0)
  })
})
