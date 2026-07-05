import { motion } from "framer-motion"
import { Moon, Radar, Sun } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Switch } from "@/components/ui/switch"
import { useHealth } from "@/api/queries"

interface HeaderProps {
  isDark: boolean
  onToggleDark: (value: boolean) => void
}

export function Header({ isDark, onToggleDark }: HeaderProps) {
  const { data: health, isError } = useHealth()

  return (
    <motion.header
      initial={{ opacity: 0, y: -8 }}
      animate={{ opacity: 1, y: 0 }}
      className="flex items-center justify-between border-b px-6 py-4"
    >
      <div className="flex items-center gap-2">
        <Radar className="size-6 text-primary" />
        <div>
          <h1 className="text-base font-semibold leading-tight">TrackVision</h1>
          <p className="text-xs text-muted-foreground leading-tight">
            Real-time multi-object tracking
          </p>
        </div>
      </div>

      <div className="flex items-center gap-3">
        {isError && <Badge variant="destructive">backend unreachable</Badge>}
        {health && (
          <>
            <Badge variant="outline">device: {health.device}</Badge>
            <Badge variant="outline">tracker: {health.tracker}</Badge>
          </>
        )}
        <div className="flex items-center gap-2 pl-2">
          <Sun className="size-4 text-muted-foreground" />
          <Switch checked={isDark} onCheckedChange={onToggleDark} />
          <Moon className="size-4 text-muted-foreground" />
        </div>
      </div>
    </motion.header>
  )
}
