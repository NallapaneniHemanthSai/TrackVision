import type { MetricSample } from "@/hooks/useSessionMetrics"

const CSV_HEADER = "timestamp_ms,iso_time,fps,active_tracks,line_in,line_out"

export function metricsToCsv(samples: MetricSample[]): string {
  const rows = samples.map(
    (s) =>
      `${s.t},${new Date(s.t).toISOString()},${s.fps.toFixed(2)},${s.activeTracks},${s.lineIn},${s.lineOut}`,
  )
  return [CSV_HEADER, ...rows].join("\n")
}

export function metricsToJson(samples: MetricSample[]): string {
  return JSON.stringify(samples, null, 2)
}

/** Triggers a client-side file download (browser only). */
export function downloadFile(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType })
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement("a")
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}
