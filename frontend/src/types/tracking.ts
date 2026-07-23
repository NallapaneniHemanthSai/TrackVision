export type SourceKind = "webcam" | "upload" | "rtsp" | "demo"

export interface SourceSpec {
  kind: SourceKind
  camera_index?: number
  video_id?: string
  rtsp_url?: string
}

import type { Annotation } from "./annotations"

export interface PipelineConfig {
  confidence: number
  iou: number
  classes: string[]
  line_y_fraction: number
  max_fps: number
  jpeg_quality: number
  detection_scale: number
  counting_line?: Annotation | null
  zones?: Annotation[]
}

export interface TrackOut {
  id: number
  cls: string
  confidence: number
  bbox: [number, number, number, number]
  centroid: [number, number]
  speed_px_s: number
  direction_deg: number | null
  trail: [number, number][]
}

export interface CountsOut {
  by_class: Record<string, number>
  active_tracks: number
  total_unique_tracks: number
  line_in: number
  line_out: number
}

export interface FrameMessage {
  type: "frame"
  frame_id: number
  timestamp: number
  frame_b64: string
  fps: number
  avg_confidence: number
  tracks: TrackOut[]
  counts: CountsOut
}

export interface ErrorMessage {
  type: "error"
  message: string
}

export type ServerMessage = FrameMessage | ErrorMessage

export interface VideoInfo {
  video_id: string
  filename: string
  size_bytes: number
}

export interface ConfigResponse {
  device: string
  tracker_name: string
  config: PipelineConfig
}

export interface RtspTestResponse {
  ok: boolean
  message: string
  width?: number | null
  height?: number | null
  fps?: number | null
}

export const DEFAULT_CLASSES = ["person", "bicycle", "car", "motorcycle", "bus", "truck"]

// Pre-fetch fallback only. Kept in sync with the backend canonical defaults in
// backend/app/defaults.py; at runtime the ControlsPanel replaces these with the
// authoritative values from GET /api/config once that request resolves.
export const DEFAULT_PIPELINE_CONFIG: PipelineConfig = {
  confidence: 0.35,
  iou: 0.45,
  classes: DEFAULT_CLASSES,
  line_y_fraction: 0.5,
  max_fps: 20,
  jpeg_quality: 80,
  detection_scale: 1.0,
}
