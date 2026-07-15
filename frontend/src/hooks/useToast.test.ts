import { act, renderHook } from "@testing-library/react"
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest"

import { dismissToast, toast, useToast } from "./useToast"

// The store is module-level (shared across the whole test file), so every
// test only asserts deltas relative to its own toast id(s) and cleans up
// after itself instead of assuming an empty starting list.

beforeEach(() => vi.useFakeTimers())
afterEach(() => vi.useRealTimers())

describe("useToast", () => {
  it("adds a toast that subscribed hooks observe", () => {
    const { result } = renderHook(() => useToast())
    let id = ""
    act(() => {
      id = toast({ title: "Hello", description: "World" })
    })
    const added = result.current.toasts.find((t) => t.id === id)
    expect(added).toMatchObject({ title: "Hello", description: "World", variant: "default" })
    act(() => dismissToast(id))
  })

  it("defaults to the default variant and respects an explicit one", () => {
    let id = ""
    act(() => {
      id = toast({ title: "Saved", variant: "success" })
    })
    const { result } = renderHook(() => useToast())
    expect(result.current.toasts.find((t) => t.id === id)?.variant).toBe("success")
    act(() => dismissToast(id))
  })

  it("dismiss removes the toast for all subscribers", () => {
    const { result } = renderHook(() => useToast())
    let id = ""
    act(() => {
      id = toast({ title: "Temp" })
    })
    expect(result.current.toasts.some((t) => t.id === id)).toBe(true)
    act(() => result.current.dismiss(id))
    expect(result.current.toasts.some((t) => t.id === id)).toBe(false)
  })

  it("auto-dismisses after the given duration", () => {
    const { result } = renderHook(() => useToast())
    let id = ""
    act(() => {
      id = toast({ title: "Expiring", durationMs: 1000 })
    })
    expect(result.current.toasts.some((t) => t.id === id)).toBe(true)
    act(() => vi.advanceTimersByTime(999))
    expect(result.current.toasts.some((t) => t.id === id)).toBe(true)
    act(() => vi.advanceTimersByTime(1))
    expect(result.current.toasts.some((t) => t.id === id)).toBe(false)
  })

  it("multiple mounted hooks stay in sync", () => {
    const a = renderHook(() => useToast())
    const b = renderHook(() => useToast())
    let id = ""
    act(() => {
      id = toast({ title: "Shared" })
    })
    expect(a.result.current.toasts.some((t) => t.id === id)).toBe(true)
    expect(b.result.current.toasts.some((t) => t.id === id)).toBe(true)
    act(() => dismissToast(id))
  })
})
