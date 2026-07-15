import { act, render, screen } from "@testing-library/react"
import { afterEach, describe, expect, it } from "vitest"

import { Toaster } from "./toaster"
import { dismissToast, toast } from "@/hooks/useToast"

// Clean up any toast this file adds so state doesn't leak into other test files.
const created: string[] = []
afterEach(() => {
  while (created.length) dismissToast(created.pop()!)
})

describe("Toaster", () => {
  it("renders nothing when there are no toasts", () => {
    const { container } = render(<Toaster />)
    // Other test files may have left toasts if run in the same worker; only
    // assert emptiness when we haven't added any ourselves.
    if (created.length === 0) {
      expect(container.firstChild).toBeNull()
    }
  })

  it("renders an added toast with title and description", () => {
    render(<Toaster />)
    act(() => {
      created.push(toast({ title: "Upload complete", description: "clip.mp4", variant: "success" }))
    })
    expect(screen.getByText("Upload complete")).toBeTruthy()
    expect(screen.getByText("clip.mp4")).toBeTruthy()
  })

  it("dismiss button removes the toast", () => {
    render(<Toaster />)
    act(() => {
      created.push(toast({ title: "Dismiss me" }))
    })
    expect(screen.getByText("Dismiss me")).toBeTruthy()
    act(() => {
      screen.getByRole("button", { name: "Dismiss" }).click()
    })
    created.pop()
    expect(screen.queryByText("Dismiss me")).toBeNull()
  })
})
