import { CheckCircle2, X, XCircle } from "lucide-react"

import { cn } from "@/lib/utils"
import { useToast } from "@/hooks/useToast"
import type { ToastVariant } from "@/hooks/useToast"

const variantClasses: Record<ToastVariant, string> = {
  default: "border-border bg-card text-card-foreground",
  success: "border-success/40 bg-success/10 text-success",
  destructive: "border-destructive/40 bg-destructive/10 text-destructive",
}

const variantIcon: Record<ToastVariant, React.ReactNode> = {
  default: null,
  success: <CheckCircle2 className="size-4 shrink-0" />,
  destructive: <XCircle className="size-4 shrink-0" />,
}

export function Toaster() {
  const { toasts, dismiss } = useToast()

  if (toasts.length === 0) return null

  return (
    <div className="pointer-events-none fixed bottom-4 right-4 z-50 flex w-80 flex-col gap-2">
      {toasts.map((t) => (
        <div
          key={t.id}
          role="status"
          className={cn(
            "pointer-events-auto flex items-start gap-2 rounded-lg border p-3 text-sm shadow-md",
            variantClasses[t.variant],
          )}
        >
          {variantIcon[t.variant]}
          <div className="flex-1">
            <p className="font-medium leading-tight">{t.title}</p>
            {t.description && <p className="text-xs opacity-90">{t.description}</p>}
          </div>
          <button
            type="button"
            aria-label="Dismiss"
            onClick={() => dismiss(t.id)}
            className="cursor-pointer opacity-60 hover:opacity-100"
          >
            <X className="size-4" />
          </button>
        </div>
      ))}
    </div>
  )
}
