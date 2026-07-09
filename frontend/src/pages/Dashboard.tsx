import { useEffect, useState } from "react"

import { AnalyticsPanel } from "@/components/dashboard/AnalyticsPanel"
import { ControlsPanel } from "@/components/dashboard/ControlsPanel"
import { Header } from "@/components/dashboard/Header"
import { StatsPanel } from "@/components/dashboard/StatsPanel"
import { TracksTable } from "@/components/dashboard/TracksTable"
import { VideoPanel } from "@/components/dashboard/VideoPanel"
import { useSessionMetrics } from "@/hooks/useSessionMetrics"
import { useTrackingStream } from "@/hooks/useTrackingStream"

export function Dashboard() {
  const [isDark, setIsDark] = useState(true)
  const stream = useTrackingStream()
  const metrics = useSessionMetrics(stream.frameId, stream.fps, stream.counts, stream.status)

  useEffect(() => {
    document.documentElement.classList.toggle("dark", isDark)
  }, [isDark])

  return (
    <div className="min-h-screen bg-background">
      <Header isDark={isDark} onToggleDark={setIsDark} />
      <main className="mx-auto grid max-w-7xl grid-cols-1 gap-4 p-6 lg:grid-cols-3">
        <div className="flex flex-col gap-4 lg:col-span-2">
          <VideoPanel
            status={stream.status}
            frameSrc={stream.frameSrc}
            errorMessage={stream.errorMessage}
            frameId={stream.frameId}
            reconnectAttempt={stream.reconnectAttempt}
          />
          <StatsPanel fps={stream.fps} avgConfidence={stream.avgConfidence} counts={stream.counts} />
          <AnalyticsPanel samples={metrics} />
          <TracksTable tracks={stream.tracks} />
        </div>
        <ControlsPanel
          status={stream.status}
          onStart={stream.start}
          onStop={stream.stop}
          onUpdateConfig={stream.updateConfig}
        />
      </main>
    </div>
  )
}
