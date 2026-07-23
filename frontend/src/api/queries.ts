import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { apiClient } from "@/api/client"
import type { ConfigResponse, RtspTestResponse, VideoInfo } from "@/types/tracking"

export function useHealth() {
  return useQuery({
    queryKey: ["health"],
    queryFn: async () => (await apiClient.get("/health")).data as {
      status: string
      app: string
      device: string
      tracker: string
    },
    refetchInterval: 15_000,
    retry: 1,
  })
}

export function useVideos() {
  return useQuery({
    queryKey: ["videos"],
    queryFn: async () => (await apiClient.get<VideoInfo[]>("/videos")).data,
  })
}

export function useUploadVideo() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (file: File) => {
      const form = new FormData()
      form.append("file", file)
      const res = await apiClient.post<VideoInfo>("/videos", form, {
        headers: { "Content-Type": "multipart/form-data" },
      })
      return res.data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["videos"] })
    },
  })
}

// Backend is the authoritative source of default pipeline config. The
// dashboard seeds its controls from this on load (see ControlsPanel), so the
// values in app/defaults.py flow through to the UI instead of being
// hardcoded twice.
export function useConfig() {
  return useQuery({
    queryKey: ["config"],
    queryFn: async () => (await apiClient.get<ConfigResponse>("/config")).data,
  })
}

// Validates an RTSP URL is reachable before committing to a full /ws/stream
// session. The backend always returns 200 (ok: true/false) rather than a 4xx
// for connectivity failures, so a rejected mutation here means a genuine
// network/transport error, not "stream unreachable" -- see the ok field.
export function useTestRtsp() {
  return useMutation({
    mutationFn: async (rtspUrl: string) =>
      (await apiClient.post<RtspTestResponse>("/rtsp/test", { rtsp_url: rtspUrl })).data,
  })
}
