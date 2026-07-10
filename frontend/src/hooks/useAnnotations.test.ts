import { act, renderHook } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { useAnnotations } from "./useAnnotations"
import { makeCountingLine } from "@/types/annotations"

describe("useAnnotations", () => {
  it("defaults to a horizontal counting line and no zones", () => {
    const { result } = renderHook(() => useAnnotations())
    expect(result.current.countingLine.type).toBe("line")
    expect(result.current.countingLine.points).toEqual([
      { x: 0, y: 0.5 },
      { x: 1, y: 0.5 },
    ])
    expect(result.current.zones).toEqual([])
  })

  it("updates the counting line", () => {
    const { result } = renderHook(() => useAnnotations())
    const moved = makeCountingLine(0.25)
    act(() => result.current.setCountingLine(moved))
    expect(result.current.countingLine.points[0].y).toBe(0.25)
  })

  it("resets to defaults", () => {
    const { result } = renderHook(() => useAnnotations())
    act(() => result.current.setCountingLine(makeCountingLine(0.9)))
    act(() => result.current.reset())
    expect(result.current.countingLine.points[0].y).toBe(0.5)
  })
})
