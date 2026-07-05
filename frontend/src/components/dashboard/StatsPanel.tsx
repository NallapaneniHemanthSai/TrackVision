import { Activity, ArrowDownToLine, ArrowUpFromLine, Gauge, Target, Users } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import type { CountsOut } from "@/types/tracking"

interface StatsPanelProps {
  fps: number
  avgConfidence: number
  counts: CountsOut | null
}

function StatTile({
  icon,
  label,
  value,
}: {
  icon: React.ReactNode
  label: string
  value: string
}) {
  return (
    <div className="flex items-center gap-3 rounded-lg border p-3">
      <div className="text-primary">{icon}</div>
      <div>
        <p className="text-xs text-muted-foreground">{label}</p>
        <p className="text-lg font-semibold leading-tight">{value}</p>
      </div>
    </div>
  )
}

export function StatsPanel({ fps, avgConfidence, counts }: StatsPanelProps) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>Live analytics</CardTitle>
      </CardHeader>
      <CardContent className="grid grid-cols-2 gap-3">
        <StatTile icon={<Activity className="size-5" />} label="FPS" value={fps.toFixed(1)} />
        <StatTile
          icon={<Target className="size-5" />}
          label="Avg. confidence"
          value={`${(avgConfidence * 100).toFixed(0)}%`}
        />
        <StatTile
          icon={<Users className="size-5" />}
          label="Active tracks"
          value={String(counts?.active_tracks ?? 0)}
        />
        <StatTile
          icon={<Gauge className="size-5" />}
          label="Unique objects seen"
          value={String(counts?.total_unique_tracks ?? 0)}
        />
        <StatTile
          icon={<ArrowDownToLine className="size-5" />}
          label="Line IN"
          value={String(counts?.line_in ?? 0)}
        />
        <StatTile
          icon={<ArrowUpFromLine className="size-5" />}
          label="Line OUT"
          value={String(counts?.line_out ?? 0)}
        />

        <div className="col-span-2 flex flex-wrap gap-2 pt-1">
          {counts && Object.keys(counts.by_class).length > 0 ? (
            Object.entries(counts.by_class).map(([cls, count]) => (
              <Badge key={cls} variant="secondary">
                {cls}: {count}
              </Badge>
            ))
          ) : (
            <p className="text-xs text-muted-foreground">No active detections by class.</p>
          )}
        </div>
      </CardContent>
    </Card>
  )
}
