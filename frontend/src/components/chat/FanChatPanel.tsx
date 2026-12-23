import { MessagesSquare, Send } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { extractApiError, postChatMessage } from '../../services/matchApi'
import type { ChatMessage } from '../../types/cricket'
import { EmptyState, ErrorBanner, LoadingBlock } from '../common/StateFeedback'

interface FanChatPanelProps {
  matchId: string | null
  messages: ChatMessage[]
  loading: boolean
  error: string | null
  onRetry: () => void
  onMessageSent: (message: ChatMessage) => void
}

export function FanChatPanel({
  matchId,
  messages,
  loading,
  error,
  onRetry,
  onMessageSent,
}: FanChatPanelProps) {
  const [draft, setDraft] = useState('')
  const [sending, setSending] = useState(false)
  const [sendError, setSendError] = useState<string | null>(null)

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const content = draft.trim()
    if (!content) return

    setSendError(null)
    if (!matchId) {
      setSendError('Join an active live match to send messages in Fan Chat.')
      return
    }

    setSending(true)
    try {
      const created = await postChatMessage(matchId, content)
      setDraft('')
      onMessageSent(created)
    } catch (err) {
      setSendError(extractApiError(err, 'Unable to send chat message.'))
    } finally {
      setSending(false)
    }
  }

  return (
    <section
      aria-labelledby="fan-chat-heading"
      className="flex flex-col rounded-2xl border border-slate-800/90 bg-[#0B1120]/90 p-5 shadow-lg shadow-black/30"
    >
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3.5">
        <div className="flex items-center gap-2.5">
          <MessagesSquare className="h-4.5 w-4.5 text-emerald-400" />
          <h2 id="fan-chat-heading" className="font-display text-base font-bold text-white">
            Fan Chat
          </h2>
        </div>
        <span className="text-[11px] font-medium text-slate-400">Live Room</span>
      </div>

      <div className="mt-4 flex-1 space-y-3">
        {loading ? (
          <LoadingBlock label="Connecting to fan chat..." rows={3} />
        ) : error ? (
          <ErrorBanner message={error} onRetry={onRetry} />
        ) : messages.length === 0 ? (
          <EmptyState
            icon={<MessagesSquare className="h-5 w-5 text-slate-400" />}
            title="No messages yet"
            description="Live fan reactions will appear here during an active match."
          />
        ) : (
          <ul className="broadcast-scroll max-h-64 space-y-2.5 overflow-y-auto pr-1">
            {messages.map((msg) => (
              <li
                key={msg.id}
                className="rounded-xl border border-slate-800/70 bg-slate-950/60 px-3.5 py-2.5"
              >
                <div className="flex items-center justify-between gap-2 text-[11px]">
                  <span className="font-semibold text-emerald-300">{msg.username}</span>
                  <span className="font-mono text-slate-500">{msg.createdAt}</span>
                </div>
                <p className="mt-1 text-xs leading-relaxed text-slate-200">{msg.content}</p>
              </li>
            ))}
          </ul>
        )}

        {sendError ? <ErrorBanner message={sendError} /> : null}
      </div>

      <form onSubmit={handleSubmit} className="mt-4 flex items-center gap-2">
        <label htmlFor="fan-chat-input" className="sr-only">
          Send a message to Fan Chat
        </label>
        <input
          id="fan-chat-input"
          type="text"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          placeholder="React to the match..."
          disabled={sending}
          className="min-w-0 flex-1 rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2 text-xs text-white placeholder-slate-500 transition focus:border-emerald-500/60 focus:outline-none"
        />
        <button
          type="submit"
          disabled={sending || !draft.trim()}
          aria-label="Send chat message"
          className="inline-flex items-center justify-center rounded-xl bg-emerald-500 p-2.5 text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
        >
          <Send className="h-3.5 w-3.5" />
        </button>
      </form>
    </section>
  )
}
