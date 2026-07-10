import { describe, expect, it } from "vitest"

import {
  clamp01,
  denormalizePoint,
  distanceToSegment,
  hitTestEndpoint,
  hitTestLine,
  lineIntersection,
  normalizePoint,
  pointInPolygon,
  polygonBounds,
  scaleLine,
  screenToNormalized,
} from "./geometry"

describe("normalize/denormalize", () => {
  it("round-trips", () => {
    expect(normalizePoint({ x: 320, y: 120 }, 640, 480)).toEqual({ x: 0.5, y: 0.25 })
    expect(denormalizePoint({ x: 0.5, y: 0.25 }, 640, 480)).toEqual({ x: 320, y: 120 })
  })
  it("guards zero-size", () => {
    expect(normalizePoint({ x: 5, y: 5 }, 0, 0)).toEqual({ x: 0, y: 0 })
  })
  it("scaleLine denormalizes both endpoints", () => {
    expect(scaleLine([{ x: 0, y: 0.5 }, { x: 1, y: 0.5 }], 200, 100)).toEqual([
      { x: 0, y: 50 },
      { x: 200, y: 50 },
    ])
  })
})

describe("clamp01", () => {
  it("clamps to [0,1]", () => {
    expect(clamp01(-0.3)).toBe(0)
    expect(clamp01(1.4)).toBe(1)
    expect(clamp01(0.5)).toBe(0.5)
  })
})

describe("distanceToSegment / hit testing", () => {
  const a = { x: 0, y: 0 }
  const b = { x: 10, y: 0 }
  it("measures perpendicular distance", () => {
    expect(distanceToSegment({ x: 5, y: 3 }, a, b)).toBeCloseTo(3)
  })
  it("clamps to endpoints", () => {
    expect(distanceToSegment({ x: -4, y: 0 }, a, b)).toBeCloseTo(4)
  })
  it("hitTestLine respects tolerance", () => {
    expect(hitTestLine({ x: 5, y: 2 }, a, b, 3)).toBe(true)
    expect(hitTestLine({ x: 5, y: 5 }, a, b, 3)).toBe(false)
  })
  it("hitTestEndpoint returns nearest index or -1", () => {
    const endpoints = [{ x: 0, y: 0 }, { x: 100, y: 100 }]
    expect(hitTestEndpoint({ x: 2, y: 2 }, endpoints, 5)).toBe(0)
    expect(hitTestEndpoint({ x: 98, y: 98 }, endpoints, 5)).toBe(1)
    expect(hitTestEndpoint({ x: 50, y: 50 }, endpoints, 5)).toBe(-1)
  })
})

describe("lineIntersection", () => {
  it("finds the crossing point", () => {
    expect(lineIntersection({ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 5, y: -5 }, { x: 5, y: 5 })).toEqual({
      x: 5,
      y: 0,
    })
  })
  it("returns null for parallel lines", () => {
    expect(lineIntersection({ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 0, y: 1 }, { x: 10, y: 1 })).toBeNull()
  })
})

describe("polygon helpers", () => {
  const square = [{ x: 0, y: 0 }, { x: 10, y: 0 }, { x: 10, y: 10 }, { x: 0, y: 10 }]
  it("pointInPolygon", () => {
    expect(pointInPolygon({ x: 5, y: 5 }, square)).toBe(true)
    expect(pointInPolygon({ x: 15, y: 5 }, square)).toBe(false)
  })
  it("polygonBounds", () => {
    expect(polygonBounds([{ x: 2, y: 3 }, { x: 8, y: 1 }, { x: 5, y: 9 }])).toEqual({
      minX: 2,
      minY: 1,
      maxX: 8,
      maxY: 9,
    })
  })
})

describe("screenToNormalized (letterbox-aware)", () => {
  it("maps center regardless of letterboxing", () => {
    // 16:9 rect (320x180) showing 4:3 content (letterboxed left/right).
    const rect = { left: 0, top: 0, width: 320, height: 180 }
    const center = screenToNormalized({ x: 160, y: 90 }, rect, 640, 480)
    expect(center.x).toBeCloseTo(0.5)
    expect(center.y).toBeCloseTo(0.5)
  })
  it("accounts for the letterbox offset at the content edge", () => {
    // 4:3 content in a 320x180 box -> scale 0.375, displayed 240x180, offsetX 40.
    const rect = { left: 0, top: 0, width: 320, height: 180 }
    const leftEdge = screenToNormalized({ x: 40, y: 90 }, rect, 640, 480)
    expect(leftEdge.x).toBeCloseTo(0)
    expect(leftEdge.y).toBeCloseTo(0.5)
  })
  it("clamps out-of-bounds points", () => {
    const rect = { left: 0, top: 0, width: 200, height: 200 }
    expect(screenToNormalized({ x: -50, y: 500 }, rect, 200, 200)).toEqual({ x: 0, y: 1 })
  })
})
