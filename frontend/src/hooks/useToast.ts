import { useEffect, useState } from "react"

export type ToastVariant = "default" | "success" | "destructive"

export interface ToastItem {
  id: string
  title: string
  description?: string
  variant: ToastVariant
}

interface ToastOptions {
  title: string
  description?: string
  variant?: ToastVariant
  /** Auto-dismiss after this many ms. Defaults to 5000. */
  durationMs?: number
}

// Module-level store (no context/provider needed) so any component can fire a
// toast without prop-drilling, while a single <Toaster/> mounted once at the
// root renders whatever is currently active. Deliberately hand-rolled instead
// of pulling in a toast library, consistent with the rest of this project.
let toasts: ToastItem[] = []
const listeners = new Set<(toasts: ToastItem[]) => void>()

function emit() {
  for (const listener of listeners) listener(toasts)
}

export function toast({ title, description, variant = "default", durationMs = 5000 }: ToastOptions): string {
  const id = crypto.randomUUID()
  toasts = [...toasts, { id, title, description, variant }]
  emit()
  setTimeout(() => dismissToast(id), durationMs)
  return id
}

export function dismissToast(id: string): void {
  toasts = toasts.filter((t) => t.id !== id)
  emit()
}

export function useToast() {
  const [state, setState] = useState<ToastItem[]>(toasts)

  useEffect(() => {
    listeners.add(setState)
    return () => {
      listeners.delete(setState)
    }
  }, [])

  return { toasts: state, toast, dismiss: dismissToast }
}
