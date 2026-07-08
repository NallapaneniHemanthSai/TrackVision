import { ArrowUp } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { colorForId } from "@/lib/trackColor"
import type { TrackOut } from "@/types/tracking"

const COMPASS = ["E", "NE", "N", "NW", "W", "SW", "S", "SE"]

// direction_deg: 0 = +x (East), 90 = up (North), measured CCW. Map to an
// 8-point compass label and a clockwise CSS rotation for the arrow icon
// (which points North / up at 0deg).
function compass(deg: number): string {
  return COMPASS[Math.round(deg / 45) % 8]
}
function arrowRotation(deg: number): number {
  return (90 - deg) % 360
}

interface TracksTableProps {
  tracks: TrackOut[]
}

export function TracksTable({ tracks }: TracksTableProps) {
  const sorted = [...tracks].sort((a, b) => a.id - b.id)

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>Active tracks</CardTitle>
        <Badge variant="secondary">{sorted.length}</Badge>
      </CardHeader>
      <CardContent>
        {sorted.length === 0 ? (
          <p className="text-xs text-muted-foreground">No active tracks.</p>
        ) : (
          <div className="max-h-72 overflow-auto">
            <table className="w-full text-sm">
              <thead className="text-muted-foreground sticky top-0 bg-card">
                <tr className="border-b text-left">
                  <th className="py-1.5 pr-2 font-medium">ID</th>
                  <th className="py-1.5 pr-2 font-medium">Class</th>
                  <th className="py-1.5 pr-2 font-medium">Conf</th>
                  <th className="py-1.5 pr-2 font-medium">Speed</th>
                  <th className="py-1.5 font-medium">Direction</th>
                </tr>
              </thead>
              <tbody>
                {sorted.map((t) => {
                  const [r, g, b] = colorForId(t.id)
                  return (
                    <tr key={t.id} className="border-b last:border-0">
                      <td className="py-1.5 pr-2">
                        <span className="inline-flex items-center gap-1.5">
                          <span
                            className="inline-block size-2.5 rounded-full"
                            style={{ backgroundColor: `rgb(${r},${g},${b})` }}
                          />
                          #{t.id}
                        </span>
                      </td>
                      <td className="py-1.5 pr-2">{t.cls}</td>
                      <td className="py-1.5 pr-2 tabular-nums">{(t.confidence * 100).toFixed(0)}%</td>
                      <td className="py-1.5 pr-2 tabular-nums">{t.speed_px_s.toFixed(0)} px/s</td>
                      <td className="py-1.5">
                        {t.direction_deg === null ? (
                          <span className="text-muted-foreground">—</span>
                        ) : (
                          <span className="inline-flex items-center gap-1 tabular-nums">
                            <ArrowUp
                              className="size-3.5"
                              style={{ transform: `rotate(${arrowRotation(t.direction_deg)}deg)` }}
                            />
                            {compass(t.direction_deg)}
                          </span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
