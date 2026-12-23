import { MessageSquareText } from 'lucide-react'
import type { BallCommentaryItem, BallOutcomeType } from '../../types/cricket'
import { EmptyState, ErrorBanner, LoadingBlock } from '../common/StateFeedback'

interface BallByBallCommentaryProps {
  deliveries: BallCommentaryItem[]
  loading: boolean
  error: string | null
  onRetry: () => void
}

function getDeliveryChip(type: BallOutcomeType, runs: number): { label: string; classes: string } {
  switch (type) {
    case 'six':
      return {
        label: '6',
        classes: 'border-amber-400/60 bg-amber-400/20 text-amber-300',
      }
    case 'four':
      return {
        label: '4',
        classes: 'border-emerald-400/60 bg-emerald-500/20 text-emerald-300',
      }
    case 'wicket':
      return {
        label: 'W',
        classes: 'border-rose-500/60 bg-rose-500/20 text-rose-300',
      }
    case 'extra':
      return {
        label: `${runs}E`,
        classes: 'border-violet-400/50 bg-violet-500/20 text-violet-300',
      }
    case 'dot':
      return {
        label: '0',
        classes: 'border-slate-700 bg-slate-900 text-slate-400',
      }
    case 'run':
    default:
      return {
        label: String(runs),
        classes: 'border-slate-700 bg-slate-800 text-slate-100',
      }
  }
}

export function BallByBallCommentary({
  deliveries,
  loading,
  error,
  onRetry,
}: BallByBallCommentaryProps) {
  return (
    <section
      aria-labelledby="commentary-heading"
      className="flex flex-col rounded-2xl border border-slate-800/90 bg-[#0B1120]/90 shadow-lg shadow-black/30"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 px-5 py-4">
        <div className="flex items-center gap-2.5">
          <MessageSquareText className="h-4.5 w-4.5 text-emerald-400" />
          <h2 id="commentary-heading" className="font-display text-base font-bold text-white">
            Ball-by-Ball Commentary
          </h2>
        </div>

        {/* Visual Legend */}
        <div className="flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
          <span className="inline-flex items-center gap-1 rounded border border-emerald-500/30 bg-emerald-500/10 px-1.5 py-0.5 text-emerald-300">
            4 Boundary
          </span>
          <span className="inline-flex items-center gap-1 rounded border border-amber-400/30 bg-amber-400/10 px-1.5 py-0.5 text-amber-300">
            6 Maximum
          </span>
          <span className="inline-flex items-center gap-1 rounded border border-rose-500/30 bg-rose-500/10 px-1.5 py-0.5 text-rose-300">
            W Wicket
          </span>
          <span className="inline-flex items-center gap-1 rounded border border-violet-500/30 bg-violet-500/10 px-1.5 py-0.5 text-violet-300">
            Extra
          </span>
        </div>
      </div>

      <div className="p-5">
        {loading ? (
          <LoadingBlock label="Loading ball-by-ball feed..." rows={4} />
        ) : error ? (
          <ErrorBanner message={error} onRetry={onRetry} />
        ) : deliveries.length === 0 ? (
          <EmptyState
            icon={<MessageSquareText className="h-5 w-5 text-slate-400" />}
            title="No deliveries recorded yet"
            description="Chronological ball-by-ball commentary will stream here as soon as play begins."
          />
        ) : (
          <ol className="broadcast-scroll max-h-[420px] space-y-3 overflow-y-auto pr-1">
            {deliveries.map((item) => {
              const chip = getDeliveryChip(item.type, item.runs)
              const isHighlight = item.type === 'four' || item.type === 'six' || item.type === 'wicket'

              return (
                <li
                  key={item.id}
                  className={`flex items-start gap-3.5 rounded-xl border p-3.5 transition ${
                    isHighlight
                      ? 'border-slate-700/90 bg-slate-900/80'
                      : 'border-slate-800/70 bg-slate-950/50'
                  }`}
                >
                  <div className="flex shrink-0 flex-col items-center gap-1">
                    <span className="font-mono text-xs font-semibold tabular-nums text-slate-400">
                      {item.overBall}
                    </span>
                    <span
                      className={`flex h-7 w-7 items-center justify-center rounded-full border font-mono text-xs font-bold ${chip.classes}`}
                    >
                      {chip.label}
                    </span>
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="font-semibold text-slate-200">
                        {item.bowlerName} to {item.batterName}
                      </span>
                      <span className="font-mono text-[11px] text-slate-500">{item.timestamp}</span>
                    </div>
                    <p className="mt-1 text-sm leading-relaxed text-slate-300">{item.description}</p>
                  </div>
                </li>
              )
            })}
          </ol>
        )}
      </div>
    </section>
  )
}
