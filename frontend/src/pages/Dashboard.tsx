import { useCallback, useEffect, useRef, useState } from "react"

import { AnalyticsPanel } from "@/components/dashboard/AnalyticsPanel"
import { ControlsPanel } from "@/components/dashboard/ControlsPanel"
import { Header } from "@/components/dashboard/Header"
import { StatsPanel } from "@/components/dashboard/StatsPanel"
import { TracksTable } from "@/components/dashboard/TracksTable"
import { VideoPanel } from "@/components/dashboard/VideoPanel"
import { useAnnotations } from "@/hooks/useAnnotations"
import { useDebouncedValue } from "@/hooks/useDebouncedValue"
import { useSessionMetrics } from "@/hooks/useSessionMetrics"
import { toast } from "@/hooks/useToast"
import { useTrackingStream } from "@/hooks/useTrackingStream"
import type { PipelineConfig, SourceSpec } from "@/types/tracking"

export function Dashboard() {
  const [isDark, setIsDark] = useState(true)
  const stream = useTrackingStream()
  const metrics = useSessionMetrics(stream.frameId, stream.fps, stream.counts, stream.status)
  const annotations = useAnnotations()

  // Surface connection-lifecycle events the user wouldn't otherwise notice
  // (a dropped tab in the background, a rejected source) as toasts, without
  // spamming one per reconnect attempt.
  const prevStatusRef = useRef(stream.status)
  useEffect(() => {
    const prev = prevStatusRef.current
    if (stream.status !== prev) {
      if (stream.status === "error") {
        toast({ title: "Stream error", description: stream.errorMessage ?? undefined, variant: "destructive" })
      } else if (stream.status === "reconnecting" && prev !== "reconnecting") {
        toast({ title: "Connection lost", description: "Reconnecting to the stream…" })
      } else if (stream.status === "streaming" && prev === "reconnecting") {
        toast({ title: "Reconnected", variant: "success" })
      }
      prevStatusRef.current = stream.status
    }
  }, [stream.status, stream.errorMessage])

  // The counting line is edited on the video overlay while the numeric config
  // lives in the controls panel. Both must be sent to the backend as one merged
  // config, so the Dashboard is the single place that composes them.
  const lastConfigRef = useRef<PipelineConfig | null>(null)
  const withAnnotations = useCallback(
    (config: PipelineConfig): PipelineConfig => ({
      ...config,
      counting_line: annotations.countingLine,
      zones: annotations.zones,
    }),
    [annotations.countingLine, annotations.zones],
  )

  const handleStart = useCallback(
    (source: SourceSpec, config: PipelineConfig) => {
      lastConfigRef.current = config
      stream.start(source, withAnnotations(config))
    },
    [stream, withAnnotations],
  )

  const handleUpdateConfig = useCallback(
    (config: PipelineConfig) => {
      lastConfigRef.current = config
      stream.updateConfig(withAnnotations(config))
    },
    [stream, withAnnotations],
  )

  // Push counting-line edits to the backend, debounced so a drag sends one
  // update after it settles rather than one per pointer move.
  const debouncedLine = useDebouncedValue(annotations.countingLine, 300)
  useEffect(() => {
    if (stream.status === "streaming" && lastConfigRef.current) {
      stream.updateConfig(withAnnotations(lastConfigRef.current))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedLine])

  useEffect(() => {
    document.documentElement.classList.toggle("dark", isDark)
  }, [isDark])

  return (
    <div className="min-h-screen bg-background">
      <Header isDark={isDark} onToggleDark={setIsDark} />
      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-4 p-6 md:grid-cols-2 lg:grid-cols-3">
        <div className="flex flex-col gap-4 lg:col-span-2">
          <VideoPanel
            status={stream.status}
            frameSrc={stream.frameSrc}
            errorMessage={stream.errorMessage}
            frameId={stream.frameId}
            reconnectAttempt={stream.reconnectAttempt}
            countingLine={annotations.countingLine}
            onCountingLineChange={annotations.setCountingLine}
          />
          <StatsPanel fps={stream.fps} avgConfidence={stream.avgConfidence} counts={stream.counts} />
          <AnalyticsPanel samples={metrics} />
          <TracksTable tracks={stream.tracks} />
        </div>
        <ControlsPanel
          status={stream.status}
          onStart={handleStart}
          onStop={stream.stop}
          onUpdateConfig={handleUpdateConfig}
        />
      </main>
    </div>
  )
}
