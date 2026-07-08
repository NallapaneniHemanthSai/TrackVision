import { act, renderHook } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { useDebouncedValue } from "./useDebouncedValue"

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe("useDebouncedValue", () => {
  it("returns the initial value immediately", () => {
    const { result } = renderHook(() => useDebouncedValue("a", 400))
    expect(result.current).toBe("a")
  })

  it("updates only after the delay elapses without further changes", () => {
    const { result, rerender } = renderHook(({ v }) => useDebouncedValue(v, 400), {
      initialProps: { v: "a" },
    })

    rerender({ v: "b" })
    expect(result.current).toBe("a") // not yet
    act(() => vi.advanceTimersByTime(399))
    expect(result.current).toBe("a")
    act(() => vi.advanceTimersByTime(1))
    expect(result.current).toBe("b")
  })

  it("collapses rapid changes into a single trailing update", () => {
    const { result, rerender } = renderHook(({ v }) => useDebouncedValue(v, 400), {
      initialProps: { v: 0 },
    })

    for (let i = 1; i <= 5; i++) {
      rerender({ v: i })
      act(() => vi.advanceTimersByTime(100)) // each change resets the timer
    }
    expect(result.current).toBe(0) // still debouncing
    act(() => vi.advanceTimersByTime(400))
    expect(result.current).toBe(5) // only the final value lands
  })
})
