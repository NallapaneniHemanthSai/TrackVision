import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"

import { apiClient } from "@/api/client"
import type { ConfigResponse, PipelineConfig, VideoInfo } from "@/types/tracking"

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

export function useConfig() {
  return useQuery({
    queryKey: ["config"],
    queryFn: async () => (await apiClient.get<ConfigResponse>("/config")).data,
  })
}

export function useUpdateConfig() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (config: PipelineConfig) =>
      (await apiClient.put<ConfigResponse>("/config", config)).data,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["config"] })
    },
  })
}
