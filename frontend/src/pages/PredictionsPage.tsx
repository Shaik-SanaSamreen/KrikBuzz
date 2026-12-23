import { Zap } from 'lucide-react'
import { PredictionsPanel } from '../components/predictions/PredictionsPanel'

export function PredictionsPage() {
  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="flex items-center gap-3 border-b border-slate-800/80 pb-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-amber-400/30 bg-amber-400/10 text-amber-300">
          <Zap className="h-5 w-5" />
        </div>
        <div>
          <h1 className="font-display text-xl font-bold text-white">Over Predictions</h1>
          <p className="text-xs text-slate-400">
            Predict runs per over (0–5, 6–10, 11+) and climb the live fan leaderboard
          </p>
        </div>
      </div>

      <PredictionsPanel matchId={null} predictionWindow={null} />
    </div>
  )
}
