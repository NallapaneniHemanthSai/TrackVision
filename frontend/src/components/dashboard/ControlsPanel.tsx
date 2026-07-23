import { useEffect, useRef, useState } from "react"
import { Loader2, Play, Square, Upload, Wifi } from "lucide-react"

import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Slider } from "@/components/ui/slider"
import { useConfig, useTestRtsp, useUploadVideo, useVideos } from "@/api/queries"
import type { StreamStatus } from "@/hooks/useTrackingStream"
import { useDebouncedValue } from "@/hooks/useDebouncedValue"
import { toast } from "@/hooks/useToast"
import { DEFAULT_CLASSES, DEFAULT_PIPELINE_CONFIG } from "@/types/tracking"
import type { PipelineConfig, SourceKind, SourceSpec } from "@/types/tracking"

interface ControlsPanelProps {
  status: StreamStatus
  onStart: (source: SourceSpec, config: PipelineConfig) => void
  onStop: () => void
  onUpdateConfig: (config: PipelineConfig) => void
}

const statusVariant: Record<StreamStatus, "default" | "secondary" | "destructive" | "outline"> = {
  idle: "outline",
  connecting: "secondary",
  streaming: "default",
  reconnecting: "secondary",
  error: "destructive",
  stopped: "outline",
}

export function ControlsPanel({ status, onStart, onStop, onUpdateConfig }: ControlsPanelProps) {
  const { data: videos } = useVideos()
  const { data: serverConfig, isLoading: isConfigLoading } = useConfig()
  const uploadVideo = useUploadVideo()
  const testRtsp = useTestRtsp()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const quickFileInputRef = useRef<HTMLInputElement>(null)
  const seededRef = useRef(false)

  const [sourceKind, setSourceKind] = useState<SourceKind>("demo")
  const [cameraIndex, setCameraIndex] = useState(0)
  const [videoId, setVideoId] = useState<string | undefined>(undefined)
  const [rtspUrl, setRtspUrl] = useState("")
  const [config, setConfig] = useState<PipelineConfig>(DEFAULT_PIPELINE_CONFIG)

  const isStreaming = status === "streaming" || status === "connecting"

  // Seed the controls from the backend's authoritative defaults exactly once,
  // when GET /api/config first resolves. After that the user owns this state,
  // so we never clobber their edits on subsequent refetches.
  useEffect(() => {
    if (serverConfig && !seededRef.current) {
      seededRef.current = true
      setConfig(serverConfig.config)
    }
  }, [serverConfig])

  // Debounce config edits so dragging a slider mid-stream sends one
  // update_config after it settles (~400ms) rather than one per pixel.
  const debouncedConfig = useDebouncedValue(config, 400)
  useEffect(() => {
    if (status === "streaming") onUpdateConfig(debouncedConfig)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedConfig])

  const buildSource = (): SourceSpec => {
    if (sourceKind === "webcam") return { kind: "webcam", camera_index: cameraIndex }
    if (sourceKind === "upload") return { kind: "upload", video_id: videoId }
    if (sourceKind === "rtsp") return { kind: "rtsp", rtsp_url: rtspUrl }
    return { kind: "demo" }
  }

  const canStart =
    !isStreaming &&
    (sourceKind !== "upload" || !!videoId) &&
    (sourceKind !== "rtsp" || rtspUrl.trim().length > 0)

  // Uploads the picked file (from Downloads or anywhere else on disk) to the
  // backend, then immediately starts a tracking session against it as soon
  // as the upload finishes -- no separate "select from list, then Start" step.
  const handleFileSelected = (file: File) => {
    setSourceKind("upload")
    uploadVideo.mutate(file, {
      onSuccess: (v) => {
        setVideoId(v.video_id)
        toast({ title: "Upload complete", description: v.filename, variant: "success" })
        onStart({ kind: "upload", video_id: v.video_id }, config)
      },
      onError: (err) => {
        toast({ title: "Upload failed", description: err.message, variant: "destructive" })
      },
    })
  }

  const handleTestRtsp = () => {
    testRtsp.mutate(rtspUrl, {
      onSuccess: (result) => {
        if (result.ok) {
          const dims = result.width && result.height ? ` (${result.width}x${result.height})` : ""
          toast({ title: "RTSP connection OK", description: `${result.message}${dims}`, variant: "success" })
        } else {
          toast({ title: "RTSP connection failed", description: result.message, variant: "destructive" })
        }
      },
      onError: (err) => {
        toast({ title: "RTSP test request failed", description: err.message, variant: "destructive" })
      },
    })
  }

  const toggleClass = (cls: string) => {
    setConfig((c) => ({
      ...c,
      classes: c.classes.includes(cls) ? c.classes.filter((x) => x !== cls) : [...c.classes, cls],
    }))
  }

  return (
    <Card>
      <CardHeader className="flex-row items-center justify-between">
        <CardTitle>Source &amp; configuration</CardTitle>
        <Badge variant={statusVariant[status]}>{status}</Badge>
      </CardHeader>
      <CardContent className="flex flex-col gap-5">
        <div className="flex flex-col gap-2 rounded-lg border border-dashed p-3">
          <Label>Quick start from a video file</Label>
          <p className="text-xs text-muted-foreground">
            Pick any video from Downloads (or elsewhere) -- it uploads and tracking starts automatically.
          </p>
          <input
            ref={quickFileInputRef}
            type="file"
            accept="video/*"
            className="hidden"
            onChange={(e) => {
              const file = e.target.files?.[0]
              if (file) handleFileSelected(file)
              e.target.value = ""
            }}
          />
          <Button
            type="button"
            variant="secondary"
            onClick={() => quickFileInputRef.current?.click()}
            disabled={uploadVideo.isPending || isStreaming}
          >
            <Upload /> {uploadVideo.isPending ? "Uploading & starting..." : "Choose video file & track"}
          </Button>
          {uploadVideo.isError && (
            <p className="text-xs text-destructive">Upload failed: {uploadVideo.error?.message}</p>
          )}
        </div>

        <div className="flex flex-col gap-2">
          <Label>Source</Label>
          <Select value={sourceKind} onValueChange={(v) => setSourceKind(v as SourceKind)}>
            <SelectTrigger>
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="demo">Demo (synthetic, no real detections)</SelectItem>
              <SelectItem value="webcam">Webcam</SelectItem>
              <SelectItem value="upload">Uploaded video</SelectItem>
              <SelectItem value="rtsp">RTSP camera</SelectItem>
            </SelectContent>
          </Select>
        </div>

        <div className="flex flex-col gap-2">
          <Label>Tracker</Label>
          {/* Read-only: the backend currently supports a single tracker. The
              selector reflects GET /api/config; ByteTrack/BoT-SORT arrive in a
              later phase and will make this editable. */}
          {isConfigLoading ? (
            <Skeleton className="h-9 w-full" />
          ) : (
            <Select value={serverConfig?.tracker_name ?? "deepsort"} disabled>
              <SelectTrigger>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value={serverConfig?.tracker_name ?? "deepsort"}>
                  {serverConfig?.tracker_name ?? "deepsort"}
                </SelectItem>
              </SelectContent>
            </Select>
          )}
          <p className="text-xs text-muted-foreground">Additional trackers arrive in a later phase.</p>
        </div>

        {sourceKind === "webcam" && (
          <div className="flex flex-col gap-2">
            <Label htmlFor="camera-index">Camera index</Label>
            <Input
              id="camera-index"
              type="number"
              min={0}
              value={cameraIndex}
              onChange={(e) => setCameraIndex(Number(e.target.value))}
            />
          </div>
        )}

        {sourceKind === "rtsp" && (
          <div className="flex flex-col gap-2">
            <Label htmlFor="rtsp-url">RTSP URL</Label>
            <Input
              id="rtsp-url"
              placeholder="rtsp://user:pass@host:554/stream"
              value={rtspUrl}
              onChange={(e) => setRtspUrl(e.target.value)}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={handleTestRtsp}
              disabled={testRtsp.isPending || rtspUrl.trim().length === 0}
            >
              {testRtsp.isPending ? <Loader2 className="animate-spin" /> : <Wifi />}
              {testRtsp.isPending ? "Testing connection..." : "Test connection"}
            </Button>
          </div>
        )}

        {sourceKind === "upload" && (
          <div className="flex flex-col gap-2">
            <Label>Uploaded videos</Label>
            <Select value={videoId} onValueChange={setVideoId}>
              <SelectTrigger>
                <SelectValue placeholder="Select a video" />
              </SelectTrigger>
              <SelectContent>
                {videos?.map((v) => (
                  <SelectItem key={v.video_id} value={v.video_id}>
                    {v.filename}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <input
              ref={fileInputRef}
              type="file"
              accept="video/*"
              className="hidden"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) handleFileSelected(file)
                e.target.value = ""
              }}
            />
            <Button
              type="button"
              variant="outline"
              size="sm"
              onClick={() => fileInputRef.current?.click()}
              disabled={uploadVideo.isPending || isStreaming}
            >
              <Upload /> {uploadVideo.isPending ? "Uploading & starting..." : "Upload another video & track"}
            </Button>
          </div>
        )}

        <div className="flex flex-col gap-2">
          <Label>Confidence threshold: {config.confidence.toFixed(2)}</Label>
          <Slider
            min={0.05}
            max={0.95}
            step={0.05}
            value={[config.confidence]}
            onValueChange={([v]) => setConfig((c) => ({ ...c, confidence: v }))}
          />
        </div>

        <div className="flex flex-col gap-2">
          <Label>IoU threshold: {config.iou.toFixed(2)}</Label>
          <Slider
            min={0.05}
            max={0.95}
            step={0.05}
            value={[config.iou]}
            onValueChange={([v]) => setConfig((c) => ({ ...c, iou: v }))}
          />
        </div>

        <div className="flex flex-col gap-1">
          <Label>Counting line</Label>
          <p className="text-xs text-muted-foreground">
            Drag the cyan line (or its endpoints) on the video to position it.
          </p>
        </div>

        <div className="flex flex-col gap-2">
          <Label>Max FPS: {config.max_fps}</Label>
          <Slider
            min={1}
            max={30}
            step={1}
            value={[config.max_fps]}
            onValueChange={([v]) => setConfig((c) => ({ ...c, max_fps: v }))}
          />
        </div>

        <div className="flex flex-col gap-2">
          <Label>JPEG quality: {config.jpeg_quality}</Label>
          <Slider
            min={30}
            max={95}
            step={5}
            value={[config.jpeg_quality]}
            onValueChange={([v]) => setConfig((c) => ({ ...c, jpeg_quality: v }))}
          />
        </div>

        <div className="flex flex-col gap-2">
          <Label>Inference scale: {(config.detection_scale * 100).toFixed(0)}%</Label>
          <Slider
            min={0.25}
            max={1}
            step={0.05}
            value={[config.detection_scale]}
            onValueChange={([v]) => setConfig((c) => ({ ...c, detection_scale: v }))}
          />
          <p className="text-xs text-muted-foreground">
            Detect on a smaller frame for speed; boxes are mapped back to full resolution.
          </p>
        </div>

        <div className="flex flex-col gap-2">
          <Label>Detected classes</Label>
          <div className="flex flex-wrap gap-2">
            {DEFAULT_CLASSES.map((cls) => (
              <button
                key={cls}
                type="button"
                onClick={() => toggleClass(cls)}
                className="cursor-pointer"
              >
                <Badge variant={config.classes.includes(cls) ? "default" : "outline"}>{cls}</Badge>
              </button>
            ))}
          </div>
        </div>

        <div className="flex gap-2 pt-2">
          <Button className="flex-1" disabled={!canStart} onClick={() => onStart(buildSource(), config)}>
            <Play /> Start
          </Button>
          <Button
            className="flex-1"
            variant="destructive"
            disabled={!isStreaming}
            onClick={onStop}
          >
            <Square /> Stop
          </Button>
        </div>
      </CardContent>
    </Card>
  )
}
