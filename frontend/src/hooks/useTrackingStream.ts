import { useCallback, useEffect, useRef, useState } from "react"

import { WS_BASE_URL } from "@/api/client"
import type { CountsOut, PipelineConfig, SourceSpec, TrackOut } from "@/types/tracking"

export type StreamStatus = "idle" | "connecting" | "streaming" | "reconnecting" | "error" | "stopped"

// Exponential backoff for transport drops: 1s, 2s, 4s, 8s, capped at 15s.
const RECONNECT_BASE_MS = 1000
const RECONNECT_MAX_MS = 15000

interface StreamState {
  status: StreamStatus
  frameSrc: string | null
  tracks: TrackOut[]
  counts: CountsOut | null
  fps: number
  avgConfidence: number
  frameId: number
  errorMessage: string | null
  reconnectAttempt: number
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
  reconnectAttempt: 0,
}

interface StartArgs {
  source: SourceSpec
  config: PipelineConfig
}

export function useTrackingStream() {
  const [state, setState] = useState<StreamState>(initialState)

  const wsRef = useRef<WebSocket | null>(null)
  const lastStartRef = useRef<StartArgs | null>(null)
  // Set when the close is expected (user stop, unmount, or a terminal server
  // error) so onclose knows not to schedule a reconnect.
  const intentionalRef = useRef(false)
  const attemptRef = useRef(0)
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null)

  const clearReconnectTimer = useCallback(() => {
    if (reconnectTimerRef.current !== null) {
      clearTimeout(reconnectTimerRef.current)
      reconnectTimerRef.current = null
    }
  }, [])

  const connect = useCallback(() => {
    const startArgs = lastStartRef.current
    if (!startArgs) return

    const ws = new WebSocket(`${WS_BASE_URL}/ws/stream`)
    wsRef.current = ws

    ws.onopen = () => {
      ws.send(JSON.stringify({ type: "start", ...startArgs }))
    }

    ws.onmessage = (event) => {
      const msg = JSON.parse(event.data)
      if (msg.type === "error") {
        // Application-level errors (bad source, rate limit) won't fix on
        // reconnect -- surface them and stop, don't storm the server.
        intentionalRef.current = true
        setState((s) => ({ ...s, status: "error", errorMessage: msg.message }))
        ws.close()
        return
      }
      if (msg.type === "frame") {
        attemptRef.current = 0
        setState((s) => ({
          ...s,
          status: "streaming",
          reconnectAttempt: 0,
          frameSrc: `data:image/jpeg;base64,${msg.frame_b64}`,
          tracks: msg.tracks,
          counts: msg.counts,
          fps: msg.fps,
          avgConfidence: msg.avg_confidence,
          frameId: msg.frame_id,
        }))
      }
    }

    ws.onclose = () => {
      // Ignore a superseded socket (a newer start/reconnect already replaced it)
      // so its late close event can't trigger a spurious reconnect.
      if (wsRef.current !== ws) return
      wsRef.current = null
      if (intentionalRef.current) return

      // Unexpected drop -> reconnect with exponential backoff.
      attemptRef.current += 1
      const delay = Math.min(RECONNECT_MAX_MS, RECONNECT_BASE_MS * 2 ** (attemptRef.current - 1))
      setState((s) => ({ ...s, status: "reconnecting", reconnectAttempt: attemptRef.current }))
      clearReconnectTimer()
      reconnectTimerRef.current = setTimeout(connect, delay)
    }
  }, [clearReconnectTimer])

  const start = useCallback(
    (source: SourceSpec, config: PipelineConfig) => {
      clearReconnectTimer()
      // Detach the previous socket first; the stale-socket guard in onclose
      // then ignores its close event instead of reconnecting it.
      const previous = wsRef.current
      wsRef.current = null
      previous?.close()

      lastStartRef.current = { source, config }
      intentionalRef.current = false
      attemptRef.current = 0
      setState({ ...initialState, status: "connecting" })
      connect()
    },
    [clearReconnectTimer, connect]
  )

  const stop = useCallback(() => {
    intentionalRef.current = true
    clearReconnectTimer()
    const ws = wsRef.current
    wsRef.current = null
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: "stop" }))
    }
    ws?.close()
    setState((s) => ({ ...s, status: "stopped", reconnectAttempt: 0 }))
  }, [clearReconnectTimer])

  const updateConfig = useCallback((config: PipelineConfig) => {
    // Keep the latest config so a reconnect restarts with it.
    if (lastStartRef.current) lastStartRef.current = { ...lastStartRef.current, config }
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify({ type: "update_config", config }))
    }
  }, [])

  useEffect(() => {
    return () => {
      intentionalRef.current = true
      clearReconnectTimer()
      wsRef.current?.close()
    }
  }, [clearReconnectTimer])

  return { ...state, start, stop, updateConfig }
}
