import { Download } from "lucide-react"

import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { MetricSample } from "@/hooks/useSessionMetrics"
import { downloadFile, metricsToCsv, metricsToJson } from "@/lib/metricsExport"

function Sparkline({ values, label }: { values: number[]; label: string }) {
  if (values.length < 2) {
    return <p className="text-xs text-muted-foreground">Collecting {label}…</p>
  }
  const w = 240
  const h = 40
  const max = Math.max(...values)
  const min = Math.min(...values)
  const range = max - min || 1
  const points = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * w
      const y = h - ((v - min) / range) * h
      return `${x.toFixed(1)},${y.toFixed(1)}`
    })
    .join(" ")
  return (
    <svg viewBox={`0 0 ${w} ${h}`} className="h-10 w-full text-primary" preserveAspectRatio="none">
      <polyline points={points} fill="none" stroke="currentColor" strokeWidth={1.5} vectorEffect="non-scaling-stroke" />
    </svg>
  )
}

function crossingsPerMinute(samples: MetricSample[]): number {
  if (samples.length < 2) return 0
  const first = samples[0]
  const last = samples[samples.length - 1]
  const minutes = (last.t - first.t) / 60_000
  if (minutes <= 0) return 0
  const delta = last.lineIn + last.lineOut - (first.lineIn + first.lineOut)
  return delta / minutes
}

interface AnalyticsPanelProps {
  samples: MetricSample[]
}

export function AnalyticsPanel({ samples }: AnalyticsPanelProps) {
  const hasData = samples.length > 0
  const latest = hasData ? samples[samples.length - 1] : null

  const exportFile = (kind: "csv" | "json") => {
    const stamp = new Date().toISOString().replace(/[:.]/g, "-")
    if (kind === "csv") {
      downloadFile(`trackvision-metrics-${stamp}.csv`, metricsToCsv(samples), "text/csv")
    } else {
      downloadFile(`trackvision-metrics-${stamp}.json`, metricsToJson(samples), "application/json")
    }
  }

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>Session analytics (last 60s)</CardTitle>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" disabled={!hasData} onClick={() => exportFile("csv")}>
            <Download /> CSV
          </Button>
          <Button variant="outline" size="sm" disabled={!hasData} onClick={() => exportFile("json")}>
            <Download /> JSON
          </Button>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <div className="grid grid-cols-3 gap-3 text-sm">
          <div>
            <p className="text-xs text-muted-foreground">Samples</p>
            <p className="text-lg font-semibold tabular-nums">{samples.length}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Crossings/min</p>
            <p className="text-lg font-semibold tabular-nums">{crossingsPerMinute(samples).toFixed(1)}</p>
          </div>
          <div>
            <p className="text-xs text-muted-foreground">Current FPS</p>
            <p className="text-lg font-semibold tabular-nums">{(latest?.fps ?? 0).toFixed(1)}</p>
          </div>
        </div>

        <div className="flex flex-col gap-1">
          <p className="text-xs text-muted-foreground">FPS</p>
          <Sparkline values={samples.map((s) => s.fps)} label="FPS" />
        </div>
        <div className="flex flex-col gap-1">
          <p className="text-xs text-muted-foreground">Active tracks</p>
          <Sparkline values={samples.map((s) => s.activeTracks)} label="active tracks" />
        </div>
      </CardContent>
    </Card>
  )
}
