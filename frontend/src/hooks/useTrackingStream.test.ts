import { act, renderHook } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { useTrackingStream } from "./useTrackingStream"
import type { PipelineConfig, SourceSpec } from "@/types/tracking"

/** Fake WebSocket driven by the test (jsdom has none). Records sends and lets
 *  the test simulate the server via open()/emit()/close(). */
class FakeWebSocket {
  static readonly OPEN = 1
  static readonly CLOSED = 3
  static instances: FakeWebSocket[] = []

  url: string
  readyState = 0
  sent: string[] = []
  onopen: (() => void) | null = null
  onmessage: ((ev: { data: string }) => void) | null = null
  onerror: (() => void) | null = null
  onclose: (() => void) | null = null

  constructor(url: string) {
    this.url = url
    FakeWebSocket.instances.push(this)
  }
  send(data: string) {
    this.sent.push(data)
  }
  close() {
    if (this.readyState === FakeWebSocket.CLOSED) return
    this.readyState = FakeWebSocket.CLOSED
    this.onclose?.()
  }
  open() {
    this.readyState = FakeWebSocket.OPEN
    this.onopen?.()
  }
  emit(message: unknown) {
    this.onmessage?.({ data: JSON.stringify(message) })
  }
}

const latest = () => FakeWebSocket.instances[FakeWebSocket.instances.length - 1]

const source: SourceSpec = { kind: "demo" }
const config: PipelineConfig = {
  confidence: 0.35,
  iou: 0.45,
  classes: ["person"],
  line_y_fraction: 0.5,
  max_fps: 20,
  jpeg_quality: 80,
  detection_scale: 1.0,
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
  FakeWebSocket.instances = []
  ;(globalThis as unknown as { WebSocket: typeof WebSocket }).WebSocket =
    FakeWebSocket as unknown as typeof WebSocket
  vi.useFakeTimers()
})

afterEach(() => {
  vi.useRealTimers()
})

describe("useTrackingStream", () => {
  it("starts idle", () => {
    const { result } = renderHook(() => useTrackingStream())
    expect(result.current.status).toBe("idle")
    expect(result.current.frameSrc).toBeNull()
  })

  it("connects and sends a start message on open", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    expect(result.current.status).toBe("connecting")

    act(() => latest().open())
    const sent = JSON.parse(latest().sent[0])
    expect(sent.type).toBe("start")
    expect(sent.source).toEqual(source)
    expect(sent.config).toEqual(config)
  })

  it("maps a frame message into streaming state", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    act(() => latest().open())
    act(() => latest().emit(frameMessage))

    expect(result.current.status).toBe("streaming")
    expect(result.current.frameSrc).toBe("data:image/jpeg;base64,AAA")
    expect(result.current.fps).toBe(12.5)
    expect(result.current.frameId).toBe(7)
  })

  it("surfaces a server error and does not reconnect", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    act(() => latest().open())
    act(() => latest().emit({ type: "error", message: "Could not open video source: 0" }))

    expect(result.current.status).toBe("error")
    expect(result.current.errorMessage).toBe("Could not open video source: 0")

    const before = FakeWebSocket.instances.length
    act(() => vi.advanceTimersByTime(30000))
    expect(FakeWebSocket.instances.length).toBe(before) // no reconnect attempt
  })

  it("sends stop, becomes stopped, and does not reconnect", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    act(() => latest().open())
    act(() => latest().emit(frameMessage))

    act(() => result.current.stop())
    expect(JSON.parse(latest().sent.at(-1)!).type).toBe("stop")
    expect(result.current.status).toBe("stopped")

    const before = FakeWebSocket.instances.length
    act(() => vi.advanceTimersByTime(30000))
    expect(FakeWebSocket.instances.length).toBe(before)
  })

  it("reconnects with backoff after an unexpected drop", () => {
    const { result } = renderHook(() => useTrackingStream())
    act(() => result.current.start(source, config))
    act(() => latest().open())
    act(() => latest().emit(frameMessage))
    expect(result.current.status).toBe("streaming")

    // Simulate a transport drop (no user stop, no server error).
    act(() => latest().close())
    expect(result.current.status).toBe("reconnecting")
    expect(result.current.reconnectAttempt).toBe(1)

    const afterDrop = FakeWebSocket.instances.length
    act(() => vi.advanceTimersByTime(1000)) // first backoff step
    expect(FakeWebSocket.instances.length).toBe(afterDrop + 1)

    // The fresh socket re-sends start and, on a frame, returns to streaming.
    act(() => latest().open())
    expect(JSON.parse(latest().sent[0]).type).toBe("start")
    act(() => latest().emit(frameMessage))
    expect(result.current.status).toBe("streaming")
    expect(result.current.reconnectAttempt).toBe(0)
  })
})
