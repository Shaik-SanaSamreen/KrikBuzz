import { Mic, MicOff, Send, Sparkles } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { askMatchAssistant, extractApiError } from '../../services/matchApi'
import type { AskMatchExchange } from '../../types/cricket'
import { EmptyState, ErrorBanner, LoadingBlock } from '../common/StateFeedback'

interface AskMatchPanelProps {
  matchId: string | null
}

interface SpeechRecognitionAlternativeLike {
  transcript: string
}

interface SpeechRecognitionResultLike {
  0: SpeechRecognitionAlternativeLike
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>
}

interface SpeechRecognitionLike {
  lang: string
  interimResults: boolean
  maxAlternatives: number
  onresult: ((event: SpeechRecognitionEventLike) => void) | null
  onerror: (() => void) | null
  onend: (() => void) | null
  start: () => void
  stop: () => void
}

type SpeechRecognitionCtor = new () => SpeechRecognitionLike

function getSpeechRecognitionCtor(): SpeechRecognitionCtor | null {
  const win = window as unknown as {
    SpeechRecognition?: SpeechRecognitionCtor
    webkitSpeechRecognition?: SpeechRecognitionCtor
  }
  return win.SpeechRecognition ?? win.webkitSpeechRecognition ?? null
}

const SUGGESTED_PROMPTS = [
  'What is the current required run rate?',
  'Summarize the last 3 overs',
  'Who has the best economy rate so far?',
]

export function AskMatchPanel({ matchId }: AskMatchPanelProps) {
  const [question, setQuestion] = useState('')
  const [exchanges, setExchanges] = useState<AskMatchExchange[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [listening, setListening] = useState(false)

  const speechSupported = typeof window !== 'undefined' && getSpeechRecognitionCtor() !== null

  const handleVoiceInput = () => {
    const Ctor = getSpeechRecognitionCtor()
    if (!Ctor || listening) return

    const recognition = new Ctor()
    recognition.lang = 'en-US'
    recognition.interimResults = false
    recognition.maxAlternatives = 1

    setListening(true)
    recognition.onresult = (event) => {
      const transcript = event.results[0]?.[0]?.transcript
      if (transcript) {
        setQuestion(transcript)
      }
    }
    recognition.onerror = () => setListening(false)
    recognition.onend = () => setListening(false)
    recognition.start()
  }

  const handleAsk = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const trimmed = question.trim()
    if (!trimmed) return

    setError(null)
    setLoading(true)
    try {
      const response = await askMatchAssistant(matchId, trimmed)
      setExchanges((prev) => [response, ...prev])
      setQuestion('')
    } catch (err) {
      setError(
        extractApiError(
          err,
          'AI match assistant is not available yet. Backend AI endpoint will be connected in a later phase.',
        ),
      )
    } finally {
      setLoading(false)
    }
  }

  return (
    <section
      aria-labelledby="ask-match-heading"
      className="flex flex-col rounded-2xl border border-amber-400/20 bg-gradient-to-b from-[#11182C] to-[#0B1120] p-5 shadow-lg shadow-black/30"
    >
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3.5">
        <div className="flex items-center gap-2.5">
          <div className="flex h-7 w-7 items-center justify-center rounded-lg border border-amber-400/30 bg-amber-400/10 text-amber-300">
            <Sparkles className="h-4 w-4" />
          </div>
          <div>
            <h2 id="ask-match-heading" className="font-display text-base font-bold text-white">
              Ask the Match
            </h2>
            <p className="text-[11px] text-slate-400">AI-powered match context &amp; stats Q&amp;A</p>
          </div>
        </div>
        <span className="rounded-md border border-amber-400/25 bg-amber-400/10 px-2 py-0.5 font-mono text-[10px] font-semibold text-amber-300 uppercase">
          AI
        </span>
      </div>

      {/* Quick prompt chips (populate input only) */}
      <div className="mt-3 flex flex-wrap gap-1.5">
        {SUGGESTED_PROMPTS.map((prompt) => (
          <button
            key={prompt}
            type="button"
            onClick={() => setQuestion(prompt)}
            className="rounded-full border border-slate-800 bg-slate-950/70 px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-amber-400/40 hover:text-amber-200"
          >
            {prompt}
          </button>
        ))}
      </div>

      {/* Answer Area */}
      <div className="mt-4 flex-1 space-y-3">
        {loading ? (
          <LoadingBlock label="Analyzing match context..." rows={2} />
        ) : error ? (
          <ErrorBanner message={error} />
        ) : null}

        {exchanges.length === 0 && !loading ? (
          <EmptyState
            icon={<Sparkles className="h-5 w-5 text-amber-300" />}
            title="Ask anything about the match"
            description="Ask about run rates, partnerships, bowler spells, or momentum shifts once live match AI is connected."
          />
        ) : (
          <div className="broadcast-scroll max-h-60 space-y-3 overflow-y-auto pr-1">
            {exchanges.map((item) => (
              <div
                key={item.id}
                className="rounded-xl border border-slate-800/80 bg-slate-950/60 p-3.5 text-xs"
              >
                <div className="font-semibold text-amber-300">Q: {item.question}</div>
                <p className="mt-1.5 leading-relaxed text-slate-200">{item.answer}</p>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Question Input + Optional Voice Mic */}
      <form onSubmit={handleAsk} className="mt-4 flex items-center gap-2">
        <label htmlFor="ask-match-input" className="sr-only">
          Ask a question about the match
        </label>
        <input
          id="ask-match-input"
          type="text"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder="Ask about run rate, wickets, or tactics..."
          disabled={loading}
          className="min-w-0 flex-1 rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2 text-xs text-white placeholder-slate-500 transition focus:border-amber-400/60 focus:outline-none"
        />
        {speechSupported ? (
          <button
            type="button"
            onClick={handleVoiceInput}
            disabled={loading || listening}
            aria-label={listening ? 'Listening for voice question' : 'Ask using voice'}
            title={listening ? 'Listening...' : 'Voice question'}
            className={`inline-flex items-center justify-center rounded-xl border p-2.5 transition ${
              listening
                ? 'border-rose-500/60 bg-rose-500/20 text-rose-300'
                : 'border-slate-800 bg-slate-900 text-slate-300 hover:border-amber-400/40 hover:text-amber-300'
            }`}
          >
            {listening ? <MicOff className="h-3.5 w-3.5 animate-pulse" /> : <Mic className="h-3.5 w-3.5" />}
          </button>
        ) : null}
        <button
          type="submit"
          disabled={loading || !question.trim()}
          aria-label="Submit question to AI assistant"
          className="inline-flex items-center justify-center rounded-xl bg-amber-400 p-2.5 text-slate-950 transition hover:bg-amber-300 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
        >
          <Send className="h-3.5 w-3.5" />
        </button>
      </form>
    </section>
  )
}
