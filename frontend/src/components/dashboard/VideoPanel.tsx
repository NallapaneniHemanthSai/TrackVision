import { AlertTriangle, Loader2, VideoOff } from "lucide-react"

import { Card } from "@/components/ui/card"
import type { StreamStatus } from "@/hooks/useTrackingStream"

interface VideoPanelProps {
  status: StreamStatus
  frameSrc: string | null
  errorMessage: string | null
  frameId: number
  reconnectAttempt: number
}

export function VideoPanel({ status, frameSrc, errorMessage, frameId, reconnectAttempt }: VideoPanelProps) {
  return (
    <Card className="relative aspect-video w-full items-center justify-center overflow-hidden bg-black p-0!">
      {frameSrc ? (
        <img
          src={frameSrc}
          alt={`Live tracking frame ${frameId}`}
          className="h-full w-full object-contain"
        />
      ) : (
        <div className="flex flex-col items-center gap-2 text-muted-foreground">
          {status === "connecting" ? (
            <>
              <Loader2 className="size-8 animate-spin" />
              <p className="text-sm">Connecting to stream...</p>
            </>
          ) : status === "reconnecting" ? (
            <>
              <Loader2 className="size-8 animate-spin" />
              <p className="text-sm">Reconnecting… (attempt {reconnectAttempt})</p>
            </>
          ) : status === "error" ? (
            <>
              <AlertTriangle className="size-8 text-destructive" />
              <p className="text-sm text-destructive">{errorMessage ?? "Stream error"}</p>
            </>
          ) : (
            <>
              <VideoOff className="size-8" />
              <p className="text-sm">No active stream. Choose a source and press Start.</p>
            </>
          )}
        </div>
      )}

      {status === "streaming" && (
        <div className="absolute right-2 top-2 flex items-center gap-1 rounded-md bg-black/60 px-2 py-1 text-xs text-white">
          <span className="size-1.5 animate-pulse rounded-full bg-red-500" />
          LIVE
        </div>
      )}

      {status === "reconnecting" && (
        <div className="absolute right-2 top-2 flex items-center gap-1 rounded-md bg-amber-600/80 px-2 py-1 text-xs text-white">
          <Loader2 className="size-3 animate-spin" />
          Reconnecting… ({reconnectAttempt})
        </div>
      )}
    </Card>
  )
}
