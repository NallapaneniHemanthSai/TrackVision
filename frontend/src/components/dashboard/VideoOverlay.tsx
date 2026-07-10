import { useCallback, useEffect, useRef, useState } from "react"

import { clamp01, denormalizePoint, screenToNormalized } from "@/lib/geometry"
import type { Point } from "@/lib/geometry"
import type { Annotation } from "@/types/annotations"

interface VideoOverlayProps {
  /** Intrinsic frame size; the SVG viewBox uses these so normalized points
   *  letterbox identically to the object-contain video underneath. */
  contentWidth: number
  contentHeight: number
  line: Annotation
  onLineChange: (line: Annotation) => void
  editable?: boolean
}

type DragTarget =
  | { kind: "endpoint"; index: number }
  | { kind: "line"; start: Point; origin: [Point, Point] }

const ENDPOINT_RADIUS = 8

export function VideoOverlay({
  contentWidth,
  contentHeight,
  line,
  onLineChange,
  editable = true,
}: VideoOverlayProps) {
  const svgRef = useRef<SVGSVGElement>(null)
  const dragRef = useRef<DragTarget | null>(null)
  const [dragging, setDragging] = useState(false)

  const toNormalized = useCallback((clientX: number, clientY: number): Point => {
    const rect = svgRef.current?.getBoundingClientRect()
    if (!rect) return { x: 0, y: 0 }
    return screenToNormalized({ x: clientX, y: clientY }, rect, contentWidth, contentHeight)
  }, [contentWidth, contentHeight])

  const handleMove = useCallback(
    (clientX: number, clientY: number) => {
      const target = dragRef.current
      if (!target) return
      const cursor = toNormalized(clientX, clientY)
      let points = line.points
      if (target.kind === "endpoint") {
        points = line.points.map((p, i) => (i === target.index ? cursor : p))
      } else {
        const dx = cursor.x - target.start.x
        const dy = cursor.y - target.start.y
        points = target.origin.map((p) => ({ x: clamp01(p.x + dx), y: clamp01(p.y + dy) }))
      }
      onLineChange({ ...line, points })
    },
    [line, onLineChange, toNormalized],
  )

  // Track pointer globally while dragging so the drag continues smoothly even
  // if the cursor leaves the SVG.
  useEffect(() => {
    if (!dragging) return
    const onPointerMove = (e: PointerEvent) => handleMove(e.clientX, e.clientY)
    const onPointerUp = () => {
      dragRef.current = null
      setDragging(false)
    }
    window.addEventListener("pointermove", onPointerMove)
    window.addEventListener("pointerup", onPointerUp)
    return () => {
      window.removeEventListener("pointermove", onPointerMove)
      window.removeEventListener("pointerup", onPointerUp)
    }
  }, [dragging, handleMove])

  if (!contentWidth || !contentHeight) return null

  const a = denormalizePoint(line.points[0], contentWidth, contentHeight)
  const b = denormalizePoint(line.points[1], contentWidth, contentHeight)

  const startEndpointDrag = (index: number) => (e: React.PointerEvent) => {
    if (!editable) return
    e.preventDefault()
    dragRef.current = { kind: "endpoint", index }
    setDragging(true)
  }

  const startLineDrag = (e: React.PointerEvent) => {
    if (!editable) return
    e.preventDefault()
    dragRef.current = {
      kind: "line",
      start: toNormalized(e.clientX, e.clientY),
      origin: [line.points[0], line.points[1]],
    }
    setDragging(true)
  }

  return (
    <svg
      ref={svgRef}
      viewBox={`0 0 ${contentWidth} ${contentHeight}`}
      preserveAspectRatio="xMidYMid meet"
      className="pointer-events-none absolute inset-0 h-full w-full"
      data-testid="video-overlay"
    >
      {line.visible && (
        <g className={editable ? "pointer-events-auto" : ""}>
          <line
            x1={a.x}
            y1={a.y}
            x2={b.x}
            y2={b.y}
            stroke={line.color}
            strokeWidth={3}
            strokeLinecap="round"
            className={editable ? "cursor-move" : ""}
            onPointerDown={startLineDrag}
            data-testid="overlay-line"
          />
          {[a, b].map((pt, i) => (
            <circle
              key={i}
              cx={pt.x}
              cy={pt.y}
              r={ENDPOINT_RADIUS}
              fill={line.color}
              stroke="#0b1220"
              strokeWidth={2}
              className={editable ? "cursor-grab" : ""}
              onPointerDown={startEndpointDrag(i)}
              data-testid={`overlay-endpoint-${i}`}
            />
          ))}
        </g>
      )}
    </svg>
  )
}
