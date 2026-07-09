import { describe, expect, it } from "vitest"

import { metricsToCsv, metricsToJson } from "./metricsExport"
import type { MetricSample } from "@/hooks/useSessionMetrics"

const samples: MetricSample[] = [
  { t: 1700000000000, fps: 12.345, activeTracks: 2, lineIn: 1, lineOut: 0 },
  { t: 1700000001000, fps: 9.8, activeTracks: 3, lineIn: 1, lineOut: 2 },
]

describe("metricsToCsv", () => {
  it("emits a header plus one row per sample", () => {
    const lines = metricsToCsv(samples).split("\n")
    expect(lines).toHaveLength(3)
    expect(lines[0]).toBe("timestamp_ms,iso_time,fps,active_tracks,line_in,line_out")
    expect(lines[1]).toContain("1700000000000")
    expect(lines[1]).toContain("12.35") // fps rounded to 2dp
    expect(lines[1]).toContain("2,1,0")
  })

  it("returns just the header for no samples", () => {
    expect(metricsToCsv([])).toBe("timestamp_ms,iso_time,fps,active_tracks,line_in,line_out")
  })
})

describe("metricsToJson", () => {
  it("round-trips the samples", () => {
    expect(JSON.parse(metricsToJson(samples))).toEqual(samples)
  })
})
