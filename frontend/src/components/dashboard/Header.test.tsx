import { render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { Header } from "./Header"
import { useHealth } from "@/api/queries"

vi.mock("@/api/queries", () => ({
  useHealth: vi.fn(),
}))

const mockedUseHealth = vi.mocked(useHealth)

function mockHealth(overrides: Partial<ReturnType<typeof useHealth>>) {
  mockedUseHealth.mockReturnValue({
    data: undefined,
    isLoading: false,
    isError: false,
    ...overrides,
  } as unknown as ReturnType<typeof useHealth>)
}

describe("Header", () => {
  it("shows skeleton placeholders while health is loading", () => {
    mockHealth({ isLoading: true })
    const { container } = render(<Header isDark={false} onToggleDark={() => {}} />)
    expect(container.querySelectorAll('[data-slot="skeleton"]')).toHaveLength(2)
  })

  it("shows device/tracker badges once health resolves", () => {
    mockHealth({ data: { status: "ok", app: "TrackVision", device: "cpu", tracker: "deepsort" } })
    render(<Header isDark={false} onToggleDark={() => {}} />)
    expect(screen.getByText("device: cpu")).toBeTruthy()
    expect(screen.getByText("tracker: deepsort")).toBeTruthy()
  })

  it("shows an error badge when the backend is unreachable", () => {
    mockHealth({ isError: true })
    render(<Header isDark={false} onToggleDark={() => {}} />)
    expect(screen.getByText("backend unreachable")).toBeTruthy()
  })

  it("calls onToggleDark when the dark-mode switch is toggled", () => {
    mockHealth({})
    const onToggleDark = vi.fn()
    render(<Header isDark={false} onToggleDark={onToggleDark} />)
    screen.getByRole("switch").click()
    expect(onToggleDark).toHaveBeenCalledWith(true)
  })
})
