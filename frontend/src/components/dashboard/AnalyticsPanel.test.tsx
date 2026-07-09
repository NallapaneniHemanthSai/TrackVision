import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { AnalyticsPanel } from "./AnalyticsPanel"
import type { MetricSample } from "@/hooks/useSessionMetrics"

function sample(overrides: Partial<MetricSample> = {}): MetricSample {
  return { t: Date.now(), fps: 10, activeTracks: 1, lineIn: 0, lineOut: 0, ...overrides }
}

describe("AnalyticsPanel", () => {
  it("disables export and shows a collecting state with no data", () => {
    render(<AnalyticsPanel samples={[]} />)
    const csv = screen.getByRole("button", { name: /CSV/ })
    expect((csv as HTMLButtonElement).disabled).toBe(true)
    expect(screen.getAllByText(/Collecting/).length).toBeGreaterThan(0)
  })

  it("computes crossings/min over the window and enables export", () => {
    const t0 = 1_700_000_000_000
    const samples = [
      sample({ t: t0, lineIn: 0, lineOut: 0 }),
      sample({ t: t0 + 60_000, lineIn: 4, lineOut: 2 }), // +6 crossings over 1 minute
    ]
    render(<AnalyticsPanel samples={samples} />)
    expect(screen.getByText("6.0")).toBeTruthy() // crossings/min
    const csv = screen.getByRole("button", { name: /CSV/ })
    expect((csv as HTMLButtonElement).disabled).toBe(false)
  })
})
