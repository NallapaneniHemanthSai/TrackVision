/**
 * Pure 2D geometry helpers for the annotation overlay. All annotation data is
 * stored in normalized [0, 1] coordinates; these helpers convert to/from pixel
 * space and provide the hit-testing + intersection math the overlay needs.
 *
 * Keep all geometry here -- React components must not inline coordinate math.
 */
export interface Point {
  x: number
  y: number
}

export interface Rect {
  left: number
  top: number
  width: number
  height: number
}

export function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value))
}

export function normalizePoint(px: Point, width: number, height: number): Point {
  return { x: width ? px.x / width : 0, y: height ? px.y / height : 0 }
}

export function denormalizePoint(n: Point, width: number, height: number): Point {
  return { x: n.x * width, y: n.y * height }
}

export function scaleLine(line: [Point, Point], width: number, height: number): [Point, Point] {
  return [denormalizePoint(line[0], width, height), denormalizePoint(line[1], width, height)]
}

export function distance(a: Point, b: Point): number {
  return Math.hypot(a.x - b.x, a.y - b.y)
}

export function distanceToSegment(p: Point, a: Point, b: Point): number {
  const dx = b.x - a.x
  const dy = b.y - a.y
  const lenSq = dx * dx + dy * dy
  if (lenSq === 0) return distance(p, a)
  let t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / lenSq
  t = Math.min(1, Math.max(0, t))
  return distance(p, { x: a.x + t * dx, y: a.y + t * dy })
}

/** Index of the first endpoint within `radius` of `p`, else -1. */
export function hitTestEndpoint(p: Point, endpoints: Point[], radius: number): number {
  for (let i = 0; i < endpoints.length; i++) {
    if (distance(p, endpoints[i]) <= radius) return i
  }
  return -1
}

export function hitTestLine(p: Point, a: Point, b: Point, tolerance: number): boolean {
  return distanceToSegment(p, a, b) <= tolerance
}

export function pointInPolygon(p: Point, polygon: Point[]): boolean {
  let inside = false
  const n = polygon.length
  for (let i = 0, j = n - 1; i < n; j = i++) {
    const pi = polygon[i]
    const pj = polygon[j]
    if (pi.y > p.y !== pj.y > p.y && p.x < ((pj.x - pi.x) * (p.y - pi.y)) / (pj.y - pi.y) + pi.x) {
      inside = !inside
    }
  }
  return inside
}

/** Intersection point of the infinite lines a-b and c-d, or null if parallel. */
export function lineIntersection(a: Point, b: Point, c: Point, d: Point): Point | null {
  const rx = b.x - a.x
  const ry = b.y - a.y
  const sx = d.x - c.x
  const sy = d.y - c.y
  const denom = rx * sy - ry * sx
  if (Math.abs(denom) < 1e-9) return null
  const t = ((c.x - a.x) * sy - (c.y - a.y) * sx) / denom
  return { x: a.x + t * rx, y: a.y + t * ry }
}

export interface Bounds {
  minX: number
  minY: number
  maxX: number
  maxY: number
}

export function polygonBounds(polygon: Point[]): Bounds {
  const xs = polygon.map((p) => p.x)
  const ys = polygon.map((p) => p.y)
  return { minX: Math.min(...xs), minY: Math.min(...ys), maxX: Math.max(...xs), maxY: Math.max(...ys) }
}

/**
 * Convert a screen (client) point to normalized [0, 1] content coordinates for
 * an element that renders `contentWidth`x`contentHeight` content with
 * object-contain / preserveAspectRatio="meet" letterboxing inside `rect`.
 * Accounts for the letterbox offset so the mapping matches the displayed frame,
 * and stays correct after any resize (a fresh `rect` is passed in).
 */
export function screenToNormalized(
  client: Point,
  rect: Rect,
  contentWidth: number,
  contentHeight: number,
): Point {
  if (!contentWidth || !contentHeight || !rect.width || !rect.height) return { x: 0, y: 0 }
  const scale = Math.min(rect.width / contentWidth, rect.height / contentHeight)
  const displayedW = contentWidth * scale
  const displayedH = contentHeight * scale
  const offsetX = (rect.width - displayedW) / 2
  const offsetY = (rect.height - displayedH) / 2
  const nx = (client.x - rect.left - offsetX) / displayedW
  const ny = (client.y - rect.top - offsetY) / displayedH
  return { x: clamp01(nx), y: clamp01(ny) }
}
