import { useState } from 'react'
import type { FormEvent } from 'react'
import type { ChatMessage } from '../types'

type Props = {
  messages: ChatMessage[]
  busy: boolean
  onSend: (text: string) => Promise<void>
}

export function AgentChat({ messages, busy, onSend }: Props) {
  const [text, setText] = useState('分析我刚上传的舞蹈视频')

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const value = text.trim()
    if (!value || busy) return
    setText('')
    await onSend(value)
  }

  return (
    <section className="panel chat-panel">
      <header className="panel-head">
        <h2>智能体</h2>
        <span className="hint">本地规则模式可先调通，再开 LLM</span>
      </header>
      <div className="messages">
        {messages.map((m) => (
          <div key={m.id} className={`bubble ${m.role}`}>
            <p>{m.text}</p>
            {m.meta ? <small>{m.meta}</small> : null}
          </div>
        ))}
      </div>
      <form className="composer" onSubmit={submit}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="例如：分析 dance.mp4 / 登记照片 me.jpg / 列出文件"
          disabled={busy}
        />
        <button type="submit" disabled={busy}>
          {busy ? '处理中…' : '发送'}
        </button>
      </form>
    </section>
  )
}
