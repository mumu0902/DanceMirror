import { useCallback, useEffect, useMemo, useState } from 'react'
import { api } from './api/client'
import { AgentChat } from './components/AgentChat'
import { AvatarViewer } from './components/AvatarViewer'
import type { ChatMessage, PoseData } from './types'
import './App.css'

function uid() {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

export default function App() {
  const [status, setStatus] = useState<Record<string, unknown> | null>(null)
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: uid(),
      role: 'agent',
      text: '本地舞蹈智能体已就绪。先上传视频或照片，再对我说「分析视频」或「登记形象」。',
      meta: 'mode: local',
    },
  ])
  const [busy, setBusy] = useState(false)
  const [videoName, setVideoName] = useState<string | null>(null)
  const [photoName, setPhotoName] = useState<string | null>(null)
  const [photoUrl, setPhotoUrl] = useState<string | null>(null)
  const [pose, setPose] = useState<PoseData | null>(null)
  const [playing, setPlaying] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    api
      .status()
      .then(setStatus)
      .catch((e: Error) => setError(`后端未连通：${e.message}`))
  }, [])

  const context = useMemo(
    () => ({
      video_name: videoName,
      photo_name: photoName,
      display_name: 'me',
      max_frames: 90,
    }),
    [videoName, photoName],
  )

  const push = (msg: Omit<ChatMessage, 'id'>) =>
    setMessages((prev) => [...prev, { ...msg, id: uid() }])

  const onUpload = async (file: File, kind: 'video' | 'photo') => {
    setBusy(true)
    setError(null)
    try {
      const res = await api.upload(file)
      if (kind === 'video') {
        setVideoName(res.filename)
        push({ role: 'agent', text: `视频已上传：${res.filename}`, meta: res.url })
      } else {
        setPhotoName(res.filename)
        setPhotoUrl(`${api.base}${res.url}`)
        push({ role: 'agent', text: `照片已上传：${res.filename}`, meta: res.url })
      }
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  const loadPoseFromTools = async (toolResults: Array<{ name: string; result: Record<string, unknown> }>) => {
    for (const item of toolResults) {
      if (item.name === 'analyze_dance_video' && item.result?.ok) {
        const poseJson = String(item.result.pose_json || '')
        const name = poseJson.split(/[/\\]/).pop()
        if (name) {
          const data = await api.getPose(name)
          setPose(data)
          setPlaying(true)
        }
      }
      if (item.name === 'register_avatar_photo' && item.result?.ok) {
        const profile = item.result.profile as { photo_url?: string } | undefined
        if (profile?.photo_url) setPhotoUrl(`${api.base}${profile.photo_url}`)
      }
    }
  }

  const onSend = useCallback(
    async (text: string) => {
      push({ role: 'user', text })
      setBusy(true)
      setError(null)
      try {
        const res = await api.chat(text, context)
        push({
          role: 'agent',
          text: res.reply,
          meta: `mode=${res.mode}${res.llm_error ? ` | llm_error=${res.llm_error}` : ''}`,
        })
        await loadPoseFromTools(res.tool_results || [])
      } catch (e) {
        setError((e as Error).message)
      } finally {
        setBusy(false)
      }
    },
    [context],
  )

  const onAnalyzeDirect = async () => {
    if (!videoName) {
      setError('请先上传视频')
      return
    }
    setBusy(true)
    setError(null)
    try {
      const res = await api.analyze(videoName)
      const name = res.pose_json.split('/').pop()!
      const data = await api.getPose(name)
      setPose(data)
      setPlaying(true)
      push({
        role: 'agent',
        text: `直接分析完成：${res.frame_count} 帧，引擎 ${res.engine}`,
        meta: JSON.stringify(res.summary),
      })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="app">
      <header className="topbar">
        <div>
          <p className="brand">DanceMirror</p>
          <h1>舞镜 · 本地舞蹈动作智能体</h1>
        </div>
        <div className="status">
          <span className={status ? 'dot on' : 'dot'} />
          {status ? `后端在线 · LLM ${status.llm_enabled ? '开' : '关'}` : '等待后端…'}
        </div>
      </header>

      {error ? <div className="banner">{error}</div> : null}

      <main className="layout">
        <section className="panel stage-panel">
          <header className="panel-head">
            <h2>3D 小人</h2>
            <div className="actions">
              <button type="button" onClick={() => setPlaying((p) => !p)} disabled={!pose}>
                {playing ? '暂停' : '播放'}
              </button>
              <button type="button" onClick={onAnalyzeDirect} disabled={!videoName || busy}>
                直接分析视频
              </button>
            </div>
          </header>
          <AvatarViewer pose={pose} playing={playing} photoUrl={photoUrl} />
          <div className="meta-row">
            <span>视频：{videoName || '未上传'}</span>
            <span>照片：{photoName || '未上传'}</span>
            <span>姿态：{pose ? `${pose.frame_count} 帧 / ${pose.engine}` : '无'}</span>
          </div>
          <div className="upload-row">
            <label className="file-btn">
              上传舞蹈视频
              <input
                type="file"
                accept="video/*"
                hidden
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  if (f) void onUpload(f, 'video')
                  e.target.value = ''
                }}
              />
            </label>
            <label className="file-btn secondary">
              上传形象照片
              <input
                type="file"
                accept="image/*"
                hidden
                onChange={(e) => {
                  const f = e.target.files?.[0]
                  if (f) void onUpload(f, 'photo')
                  e.target.value = ''
                }}
              />
            </label>
          </div>
        </section>

        <AgentChat messages={messages} busy={busy} onSend={onSend} />
      </main>
    </div>
  )
}
