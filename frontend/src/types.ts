export type Landmark = {
  name: string
  x: number
  y: number
  z: number
  visibility?: number
}

export type PoseFrame = {
  frame_index: number
  time: number
  landmarks: Landmark[]
}

export type PoseData = {
  video: string
  engine: string
  fps: number
  width: number
  height: number
  frame_count: number
  stride?: number
  frames: PoseFrame[]
}

export type ChatMessage = {
  id: string
  role: 'user' | 'agent'
  text: string
  meta?: string
}
