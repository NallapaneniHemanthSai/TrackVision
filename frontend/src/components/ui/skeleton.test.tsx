import { render } from "@testing-library/react"
import { describe, expect, it } from "vitest"

import { Skeleton } from "./skeleton"

describe("Skeleton", () => {
  it("renders a pulsing placeholder element", () => {
    const { container } = render(<Skeleton className="h-5 w-24" />)
    const el = container.querySelector('[data-slot="skeleton"]')
    expect(el).not.toBeNull()
    expect(el?.className).toContain("animate-pulse")
    expect(el?.className).toContain("h-5")
  })
})
