import { useCallback, useState } from "react"

import type { Annotation } from "@/types/annotations"
import { makeCountingLine } from "@/types/annotations"

export interface AnnotationsState {
  countingLine: Annotation
  zones: Annotation[]
  setCountingLine: (line: Annotation) => void
  setZones: (zones: Annotation[]) => void
  reset: () => void
}

/**
 * Owns all annotation editing state (the counting line today, polygon zones
 * from Phase 3) in one place, so no annotation state is scattered across
 * components. Updates are optimistic and local; the Dashboard is responsible
 * for syncing the resulting annotations to the backend config.
 *
 * Annotations persist across session restarts by design (they are re-applied to
 * each new session's config); `reset()` restores the defaults on demand.
 */
export function useAnnotations(): AnnotationsState {
  const [countingLine, setCountingLine] = useState<Annotation>(() => makeCountingLine())
  const [zones, setZones] = useState<Annotation[]>([])

  const reset = useCallback(() => {
    setCountingLine(makeCountingLine())
    setZones([])
  }, [])

  return { countingLine, zones, setCountingLine, setZones, reset }
}
