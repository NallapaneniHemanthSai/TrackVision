import { useCallback, useEffect, useRef, useState } from "react"

import { WS_BASE_URL } from "@/api/client"
import type { CountsOut, PipelineConfig, SourceSpec, TrackOut } from "@/types/tracking"

export type StreamStatus = "idle" | "connecting" | "streaming" | "error" | "stopped"

interface StreamState {
  status: StreamStatus
  frameSrc: string | null
  tracks: TrackOut[]
  counts: CountsOut | null
  fps: number
  avgConfidence: number
  frameId: number
  errorMessage: string | null
}

const initialState: StreamState = {
  status: "idle",
  frameSrc: null,
  tracks: [],
  counts: null,
  fps: 0,
  avgConfidence: 0,
  frameId: 0,
  errorMessage: null,
}

export function useTrackingStream() {
  const [state, setState] = useState<StreamState>(initialState)
  const wsRef = useRef<WebSocket | null>(null)

  const stop = useCallback(() => {
    const ws = wsRef.current
    wsRef.current = null
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "stop" }))
      ws.close()
    }
  }, [])

  const start = useCallback(
    (source: SourceSpec, config: PipelineConfig) => {
      stop()
      setState({ ...initialState, status: "connecting" })

      const ws = new WebSocket(`${WS_BASE_URL}/ws/stream`)
      wsRef.current = ws

      ws.onopen = () => {
        ws.send(JSON.stringify({ type: "start", source, config }))
      }

      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data)
        if (msg.type === "error") {
          setState((s) => ({ ...s, status: "error", errorMessage: msg.message }))
          ws.close()
          return
        }
        if (msg.type === "frame") {
          setState((s) => ({
            ...s,
            status: "streaming",
            frameSrc: `data:image/jpeg;base64,${msg.frame_b64}`,
            tracks: msg.tracks,
            counts: msg.counts,
            fps: msg.fps,
            avgConfidence: msg.avg_confidence,
            frameId: msg.frame_id,
          }))
        }
      }

      ws.onerror = () => {
        setState((s) => ({ ...s, status: "error", errorMessage: "WebSocket connection error" }))
      }

      ws.onclose = () => {
        setState((s) => (s.status === "error" ? s : { ...s, status: "stopped" }))
        if (wsRef.current === ws) wsRef.current = null
      }
    },
    [stop]
  )

  const updateConfig = useCallback((config: PipelineConfig) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "update_config", config }))
    }
  }, [])

  useEffect(() => stop, [stop])

  return { ...state, start, stop, updateConfig }
}
