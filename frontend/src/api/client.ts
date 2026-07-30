import type { PoseData } from '../types'

const API_BASE = import.meta.env.VITE_API_BASE || 'http://127.0.0.1:8000'

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init)
  if (!res.ok) {
    const text = await res.text()
    throw new Error(text || res.statusText)
  }
  return res.json() as Promise<T>
}

export type AgentChatResponse = {
  mode: string
  reply: string
  tool_results: Array<{
    name: string
    arguments: Record<string, unknown>
    result: Record<string, unknown>
  }>
  llm_error?: string
}

export const api = {
  base: API_BASE,

  status: () => request<Record<string, unknown>>('/api/status'),

  chat: (message: string, context?: Record<string, unknown>) =>
    request<AgentChatResponse>('/api/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message, context }),
    }),

  upload: async (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<{ ok: boolean; filename: string; url: string }>('/api/upload', {
      method: 'POST',
      body: form,
    })
  },

  analyze: (video_name: string, max_frames = 90) =>
    request<{
      ok: boolean
      pose_json: string
      summary: Record<string, unknown>
      engine: string
      frame_count: number
    }>('/api/analyze', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ video_name, max_frames }),
    }),

  getPose: async (poseUrlOrName: string): Promise<PoseData> => {
    if (poseUrlOrName.startsWith('/outputs/')) {
      return request<PoseData>(poseUrlOrName)
    }
    if (poseUrlOrName.endsWith('.json')) {
      const name = poseUrlOrName.split(/[/\\]/).pop()!
      return request<PoseData>(`/api/pose/${name}`)
    }
    return request<PoseData>(`/api/pose/${poseUrlOrName}`)
  },
}
