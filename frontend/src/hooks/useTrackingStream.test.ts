import { act, renderHook } from "@testing-library/react"
import { beforeEach, describe, expect, it } from "vitest"

import { useTrackingStream } from "./useTrackingStream"
import type { PipelineConfig, SourceSpec } from "@/types/tracking"

/**
 * Minimal fake WebSocket that lets a test drive the socket lifecycle by hand
 * (jsdom has no WebSocket). It records everything the hook sends and exposes
 * `open()` / `emit()` helpers to simulate the server side.
 */
class FakeWebSocket {
  static readonly OPEN = 1
  static readonly CLOSED = 3
  static last: FakeWebSocket | null = null

  url: string
  readyState = 0
  sent: string[] = []
  onopen: (() => void) | null = null
  onmessage: ((ev: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  onclose: (() => void) | null = null

  constructor(url: string) {
    this.url = url
    FakeWebSocket.last = this
  }

  send(data: string) {
    this.sent.push(data)
  }

  close() {
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.()
  }

  // --- test-only helpers to simulate the server ---
  open() {
    this.readyState = FakeWebSocket.OPEN
    this.onopen?.()
  }

  emit(message: unknown) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
}

const source: SourceSpec = { kind: "demo" }
const config: PipelineConfig = {
  confidence: 0.35,
  iou: 0.45,
  classes: ["person"],
  line_y_fraction: 0.5,
  max_fps: 20,
}

const frameMessage = {
  type: "frame",
  frame_id: 7,
  timestamp: 1,
  frame_b64: "AAA",
  fps: 12.5,
  avg_confidence: 0.8,
  tracks: [],
  counts: { by_class: {}, active_tracks: 0, total_unique_tracks: 0, line_in: 0, line_out: 0 },
}

beforeEach(() => {
  FakeWebSocket.last = null
  ;(globalThis as unknown as { WebSocket: typeof WebSocket }).WebSocket =
    FakeWebSocket as unknown as typeof WebSocket
})

describe("useTrackingStream", () => {
  it("starts in the idle state", () => {
    const { result } = renderHook(() => useTrackingStream())
    expect(result.current.status).toBe("idle")
    expect(result.current.frameSrc).toBeNull()
  })

  it("connects and sends a start message once the socket opens", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    expect(result.current.status).toBe("connecting")

    const ws = FakeWebSocket.last!
    expect(ws.url).toContain("/ws/stream")

    act(() => ws.open())
    expect(ws.sent).toHaveLength(1)
    const sent = JSON.parse(ws.sent[0])
    expect(sent.type).toBe("start")
    expect(sent.source).toEqual(source)
    expect(sent.config).toEqual(config)
  })

  it("maps a frame message into streaming state", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    const ws = FakeWebSocket.last!
    act(() => ws.open())
    act(() => ws.emit(frameMessage))

    expect(result.current.status).toBe("streaming")
    expect(result.current.frameSrc).toBe("data:image/jpeg;base64,AAA")
    expect(result.current.fps).toBe(12.5)
    expect(result.current.avgConfidence).toBe(0.8)
    expect(result.current.frameId).toBe(7)
  })

  it("surfaces a server error message and marks the stream errored", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    const ws = FakeWebSocket.last!
    act(() => ws.open())
    act(() => ws.emit({ type: "error", message: "Could not open video source: 0" }))

    expect(result.current.status).toBe("error")
    expect(result.current.errorMessage).toBe("Could not open video source: 0")
  })

  it("sends a stop message and transitions to stopped", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    const ws = FakeWebSocket.last!
    act(() => ws.open())
    act(() => ws.emit(frameMessage))

    act(() => result.current.stop())
    const lastSent = JSON.parse(ws.sent[ws.sent.length - 1])
    expect(lastSent.type).toBe("stop")
    expect(result.current.status).toBe("stopped")
  })
})
