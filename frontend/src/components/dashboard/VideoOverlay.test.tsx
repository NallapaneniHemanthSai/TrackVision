import { fireEvent, render, screen } from "@testing-library/react"
import { describe, expect, it, vi } from "vitest"

import { VideoOverlay } from "./VideoOverlay"
import { makeCountingLine } from "@/types/annotations"

function mockRect(el: Element, rect: Partial<DOMRect>) {
  el.getBoundingClientRect = () =>
    ({ left: 0, top: 0, width: 0, height: 0, right: 0, bottom: 0, x: 0, y: 0, toJSON: () => ({}), ...rect }) as DOMRect
}

function setup(rect: Partial<DOMRect> = { width: 200, height: 100 }, contentW = 200, contentH = 100) {
  const onLineChange = vi.fn()
  render(
    <VideoOverlay
      contentWidth={contentW}
      contentHeight={contentH}
      line={makeCountingLine(0.5)}
      onLineChange={onLineChange}
    />,
  )
  mockRect(screen.getByTestId("video-overlay"), rect)
  return { onLineChange }
}

describe("VideoOverlay", () => {
  it("drags an endpoint to a new normalized position", () => {
    const { onLineChange } = setup() // 200x100 rect, 200x100 content -> scale 1, no letterbox
    fireEvent.pointerDown(screen.getByTestId("overlay-endpoint-0"), { clientX: 0, clientY: 50 })
    fireEvent.pointerMove(window, { clientX: 100, clientY: 25 })

    const last = onLineChange.mock.calls.at(-1)![0]
    expect(last.points[0].x).toBeCloseTo(0.5)
    expect(last.points[0].y).toBeCloseTo(0.25)
    expect(last.points[1]).toEqual({ x: 1, y: 0.5 }) // other endpoint untouched
  })

  it("drags the whole line, translating both endpoints", () => {
    const { onLineChange } = setup()
    // Grab the line at its midpoint (100,50 px -> normalized 0.5,0.5) and move down by 0.2.
    fireEvent.pointerDown(screen.getByTestId("overlay-line"), { clientX: 100, clientY: 50 })
    fireEvent.pointerMove(window, { clientX: 100, clientY: 70 }) // +20px -> +0.2 in y

    const last = onLineChange.mock.calls.at(-1)![0]
    expect(last.points[0].y).toBeCloseTo(0.7)
    expect(last.points[1].y).toBeCloseTo(0.7)
    expect(last.points[0].x).toBeCloseTo(0)
    expect(last.points[1].x).toBeCloseTo(1)
  })

  it("maps correctly under a letterboxed (resized) rect", () => {
    // 4:3 content in a 320x180 (16:9) box -> displayed 240x180, offsetX=40.
    const { onLineChange } = setup({ width: 320, height: 180 }, 640, 480)
    fireEvent.pointerDown(screen.getByTestId("overlay-endpoint-0"), { clientX: 40, clientY: 90 })
    // client x=160 is the horizontal centre of the displayed content -> nx=0.5.
    fireEvent.pointerMove(window, { clientX: 160, clientY: 90 })

    const last = onLineChange.mock.calls.at(-1)![0]
    expect(last.points[0].x).toBeCloseTo(0.5)
    expect(last.points[0].y).toBeCloseTo(0.5)
  })

  it("renders nothing without content dimensions", () => {
    const onLineChange = vi.fn()
    render(
      <VideoOverlay contentWidth={0} contentHeight={0} line={makeCountingLine()} onLineChange={onLineChange} />,
    )
    expect(screen.queryByTestId("video-overlay")).toBeNull()
  })
})
