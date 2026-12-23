import { Award, Trophy } from 'lucide-react'
import type { LeaderboardEntry } from '../../types/cricket'
import { EmptyState, ErrorBanner, LoadingBlock } from '../common/StateFeedback'

interface LeaderboardPanelProps {
  entries: LeaderboardEntry[]
  loading: boolean
  error: string | null
  onRetry: () => void
}

function getRankBadgeStyle(rank: number): string {
  if (rank === 1) return 'border-amber-400/50 bg-amber-400/15 text-amber-300'
  if (rank === 2) return 'border-slate-300/40 bg-slate-300/10 text-slate-200'
  if (rank === 3) return 'border-amber-700/60 bg-amber-700/15 text-amber-400'
  return 'border-slate-800 bg-slate-900 text-slate-400'
}

export function LeaderboardPanel({ entries, loading, error, onRetry }: LeaderboardPanelProps) {
  return (
    <section
      aria-labelledby="leaderboard-heading"
      className="rounded-2xl border border-slate-800/90 bg-[#0B1120]/90 p-5 shadow-lg shadow-black/30"
    >
      <div className="flex items-center justify-between border-b border-slate-800/80 pb-3.5">
        <div className="flex items-center gap-2.5">
          <Trophy className="h-4.5 w-4.5 text-amber-400" />
          <h2 id="leaderboard-heading" className="font-display text-base font-bold text-white">
            Leaderboard
          </h2>
        </div>
        <span className="text-[11px] font-medium text-slate-400">Points &amp; Accuracy</span>
      </div>

      <div className="mt-4">
        {loading ? (
          <LoadingBlock label="Loading fan rankings..." rows={4} />
        ) : error ? (
          <ErrorBanner message={error} onRetry={onRetry} />
        ) : entries.length === 0 ? (
          <EmptyState
            icon={<Award className="h-5 w-5 text-amber-400" />}
            title="No leaderboard rankings yet"
            description="Fan points and prediction accuracy will appear here once predictions are scored."
          />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800/80 text-[11px] tracking-wider text-slate-400 uppercase">
                <tr>
                  <th className="py-2 pr-2 font-semibold">Rank</th>
                  <th className="py-2 pr-2 font-semibold">Fan</th>
                  <th className="py-2 pr-2 text-right font-semibold">Accuracy</th>
                  <th className="py-2 text-right font-semibold">Pts</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {entries.map((entry) => (
                  <tr key={entry.userId} className="hover:bg-slate-900/50">
                    <td className="py-2.5 pr-2">
                      <span
                        className={`inline-flex h-6 w-6 items-center justify-center rounded-full border font-mono text-[11px] font-bold ${getRankBadgeStyle(entry.rank)}`}
                      >
                        {entry.rank}
                      </span>
                    </td>
                    <td className="py-2.5 pr-2 font-medium text-slate-100">{entry.username}</td>
                    <td className="py-2.5 pr-2 text-right font-mono tabular-nums text-emerald-300">
                      {entry.accuracyPercent.toFixed(1)}%
                    </td>
                    <td className="py-2.5 text-right font-mono font-bold tabular-nums text-amber-300">
                      {entry.points}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  )
}
