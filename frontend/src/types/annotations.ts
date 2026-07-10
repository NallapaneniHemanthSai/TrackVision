// Mirrors backend/app/schemas/annotations.py. Coordinates are normalized [0,1].
export type AnnotationType = "line" | "polygon"

export interface NormPoint {
  x: number
  y: number
}

export interface Annotation {
  id: string
  type: AnnotationType
  name: string
  color: string
  visible: boolean
  points: NormPoint[]
  metadata: Record<string, string>
}

export const COUNTING_LINE_ID = "counting-line"

/** A default full-width horizontal counting line at fraction `y`. */
export function makeCountingLine(y = 0.5): Annotation {
  return {
    id: COUNTING_LINE_ID,
    type: "line",
    name: "Counting line",
    color: "#22d3ee",
    visible: true,
    points: [
      { x: 0, y },
      { x: 1, y },
    ],
    metadata: {},
  }
}
