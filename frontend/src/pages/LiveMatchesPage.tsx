import { ArrowRight, Radio, Tv } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { EmptyState, ErrorBanner, LoadingBlock } from '../components/common/StateFeedback'
import { extractApiError, fetchMatches } from '../services/matchApi'
import type { BackendMatch } from '../types/cricket'

export function LiveMatchesPage() {
  const [matches, setMatches] = useState<BackendMatch[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchMatches()
      setMatches(data)
    } catch (err) {
      setError(extractApiError(err, 'Unable to load matches.'))
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
            <Tv className="h-5 w-5" />
          </div>
          <div>
            <h1 className="font-display text-xl font-bold text-white">Live Matches</h1>
            <p className="text-xs text-slate-400">
              Active and upcoming cricket fixtures streaming into Krikbuzz Live
            </p>
          </div>
        </div>

        <Link
          to="/"
          className="inline-flex items-center gap-1.5 rounded-xl border border-emerald-500/35 bg-emerald-500/15 px-3.5 py-2 text-xs font-semibold text-emerald-300 transition hover:bg-emerald-500/25"
        >
          <span>Open Match Centre</span>
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      {loading ? (
        <LoadingBlock label="Loading fixtures..." rows={3} />
      ) : error ? (
        <ErrorBanner message={error} onRetry={() => void load()} />
      ) : matches.length === 0 ? (
        <EmptyState
          icon={<Radio className="h-5 w-5 text-emerald-400" />}
          title="No live matches streaming right now"
          description="Fixtures will appear here automatically once the backend match feed is connected."
          action={
            <Link
              to="/"
              className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500 px-4 py-2 text-xs font-semibold text-slate-950 transition hover:bg-emerald-400"
            >
              Return to Dashboard
            </Link>
          }
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {matches.map((match) => (
            <Link
              key={match.id}
              to="/"
              className="group rounded-2xl border border-slate-800/90 bg-[#0B1120] p-5 transition hover:border-emerald-500/40"
            >
              <div className="flex items-center justify-between text-xs">
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 font-semibold text-emerald-300 uppercase">
                  {match.status}
                </span>
                <span className="font-mono text-slate-400">ID: {match.id}</span>
              </div>
              <h2 className="mt-3 font-display text-lg font-bold text-white group-hover:text-emerald-300">
                {match.team_a} vs {match.team_b}
              </h2>
              {match.scoreboard ? (
                <p className="mt-1 font-mono text-sm text-slate-300">
                  {match.scoreboard.batting_team}: {match.scoreboard.total_runs}/
                  {match.scoreboard.wickets} ({match.scoreboard.overs} ov)
                </p>
              ) : null}
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
