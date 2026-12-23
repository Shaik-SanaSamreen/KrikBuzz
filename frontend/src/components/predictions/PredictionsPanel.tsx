import { CheckCircle2, Lock, Unlock, Zap } from 'lucide-react'
import { useState } from 'react'
import { extractApiError, submitOverPrediction } from '../../services/matchApi'
import type { PredictionBucket, PredictionWindow } from '../../types/cricket'
import { ErrorBanner } from '../common/StateFeedback'

interface PredictionsPanelProps {
  matchId: string | null
  predictionWindow: PredictionWindow | null
}

const BUCKETS: { value: PredictionBucket; label: string; hint: string }[] = [
  { value: '0-5', label: '0–5 Runs', hint: 'Tight / defensive over' },
  { value: '6-10', label: '6–10 Runs', hint: 'Steady rotation + 1 boundary' },
  { value: '11+', label: '11+ Runs', hint: 'Big over / multiple boundaries' },
]

export function PredictionsPanel({ matchId, predictionWindow }: PredictionsPanelProps) {
  const [selectedBucket, setSelectedBucket] = useState<PredictionBucket | null>(
    predictionWindow?.selectedBucket ?? null,
  )
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [confirmedBucket, setConfirmedBucket] = useState<PredictionBucket | null>(null)

  const isLocked = predictionWindow ? predictionWindow.isLocked : true
  const targetOverLabel =
    predictionWindow?.targetOver != null ? `Over ${predictionWindow.targetOver}` : 'Next Over'

  const handleSubmit = async () => {
    if (!selectedBucket) return
    setError(null)
    setConfirmedBucket(null)

    if (!matchId || predictionWindow?.targetOver == null || isLocked) {
      setError('Predictions cannot be submitted until an unlocked live over window is active.')
      return
    }

    setSubmitting(true)
    try {
      await submitOverPrediction(
        matchId,
        predictionWindow.inningsNumber,
        predictionWindow.targetOver,
        selectedBucket,
      )
      setConfirmedBucket(selectedBucket)
    } catch (err) {
      setError(extractApiError(err, 'Failed to submit prediction.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section
      aria-labelledby="predictions-heading"
      className="rounded-2xl border border-slate-800/90 bg-[#0B1120]/90 p-5 shadow-lg shadow-black/30"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/80 pb-3.5">
        <div className="flex items-center gap-2.5">
          <Zap className="h-4.5 w-4.5 text-amber-400" />
          <div>
            <h2 id="predictions-heading" className="font-display text-base font-bold text-white">
              Over Predictions
            </h2>
            <p className="text-xs text-slate-400">Predict total runs in {targetOverLabel}</p>
          </div>
        </div>

        {/* Explicit Locked / Unlocked Badge */}
        {isLocked ? (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-rose-500/35 bg-rose-500/10 px-2.5 py-1 text-[11px] font-semibold text-rose-300">
            <Lock className="h-3 w-3" />
            Locked
          </span>
        ) : (
          <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/35 bg-emerald-500/10 px-2.5 py-1 text-[11px] font-semibold text-emerald-300">
            <Unlock className="h-3 w-3" />
            Unlocked
          </span>
        )}
      </div>

      <div className="mt-4 space-y-4">
        <div
          className="grid grid-cols-3 gap-2.5"
          role="radiogroup"
          aria-label="Select next-over run bucket"
        >
          {BUCKETS.map((bucket) => {
            const isSelected = selectedBucket === bucket.value
            return (
              <button
                key={bucket.value}
                type="button"
                role="radio"
                aria-checked={isSelected}
                disabled={isLocked || submitting}
                onClick={() => {
                  setSelectedBucket(bucket.value)
                  setError(null)
                }}
                className={`flex flex-col items-start rounded-xl border p-3 text-left transition focus-visible:outline-2 focus-visible:outline-emerald-400 ${
                  isLocked
                    ? 'cursor-not-allowed border-slate-800/70 bg-slate-950/40 opacity-55'
                    : isSelected
                      ? 'border-emerald-400 bg-emerald-500/15 shadow-[0_0_16px_rgba(16,185,129,0.15)]'
                      : 'border-slate-800 bg-slate-950/60 hover:border-slate-700 hover:bg-slate-900/80'
                }`}
              >
                <span className="font-mono text-sm font-bold text-white">{bucket.label}</span>
                <span className="mt-1 text-[11px] leading-snug text-slate-400">{bucket.hint}</span>
              </button>
            )
          })}
        </div>

        <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-800/70 bg-slate-950/50 px-3.5 py-2.5 text-xs text-slate-400">
          <span>
            {isLocked
              ? predictionWindow?.lockReason ??
                'Locked — prediction window opens when a live match over is active.'
              : `Window is open for ${targetOverLabel}. Lock in your prediction before the first ball is bowled.`}
          </span>
        </div>

        {confirmedBucket ? (
          <div
            role="status"
            className="flex items-center gap-2 rounded-xl border border-emerald-500/30 bg-emerald-500/10 px-3.5 py-2.5 text-xs text-emerald-200"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-400" />
            <span>
              Prediction locked in for {targetOverLabel}: <strong>{confirmedBucket}</strong>
            </span>
          </div>
        ) : null}

        {error ? <ErrorBanner message={error} /> : null}

        <button
          type="button"
          onClick={handleSubmit}
          disabled={isLocked || !selectedBucket || submitting}
          className="w-full rounded-xl bg-emerald-500 px-4 py-2.5 text-xs font-bold tracking-wide text-slate-950 uppercase transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:bg-slate-800 disabled:text-slate-500"
        >
          {submitting
            ? 'Submitting...'
            : isLocked
              ? 'Predictions Locked'
              : selectedBucket
                ? `Lock In ${selectedBucket} Runs`
                : 'Select a Bucket'}
        </button>
      </div>
    </section>
  )
}
