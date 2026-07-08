import { render, screen } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { TracksTable } from "./TracksTable"
import type { TrackOut } from "@/types/tracking"

function track(overrides: Partial<TrackOut> = {}): TrackOut {
  return {
    id: 1,
    cls: "person",
    confidence: 0.9,
    bbox: [0, 0, 10, 10],
    centroid: [5, 5],
    speed_px_s: 42,
    direction_deg: 90,
    trail: [],
    ...overrides,
  }
}

describe("TracksTable", () => {
  it("shows an empty state when there are no tracks", () => {
    render(<TracksTable tracks={[]} />)
    expect(screen.getByText("No active tracks.")).toBeTruthy()
  })

  it("renders a row per track with class, confidence and speed", () => {
    render(<TracksTable tracks={[track({ id: 3, cls: "car", confidence: 0.5, speed_px_s: 100 })]} />)
    expect(screen.getByText("#3")).toBeTruthy()
    expect(screen.getByText("car")).toBeTruthy()
    expect(screen.getByText("50%")).toBeTruthy()
    expect(screen.getByText("100 px/s")).toBeTruthy()
  })

  it("sorts tracks by id ascending", () => {
    render(<TracksTable tracks={[track({ id: 9 }), track({ id: 2 }), track({ id: 5 })]} />)
    const ids = screen.getAllByText(/^#\d+$/).map((el) => el.textContent)
    expect(ids).toEqual(["#2", "#5", "#9"])
  })

  it("renders a dash for a stationary track (null direction)", () => {
    render(<TracksTable tracks={[track({ direction_deg: null })]} />)
    expect(screen.getByText("—")).toBeTruthy()
  })
})
