import axios from 'axios'
import { Trophy } from 'lucide-react'
import { useCallback, useEffect, useState } from 'react'
import { LeaderboardPanel } from '../components/leaderboard/LeaderboardPanel'
import { extractApiError, fetchLeaderboard } from '../services/matchApi'
import type { LeaderboardEntry } from '../types/cricket'

export function LeaderboardPage() {
  const [entries, setEntries] = useState<LeaderboardEntry[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const data = await fetchLeaderboard('demo')
      setEntries(data)
    } catch (err) {
      if (axios.isAxiosError(err) && err.response?.status === 404) {
        setEntries([])
      } else {
        setError(extractApiError(err, 'Unable to load leaderboard.'))
      }
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div className="flex items-center gap-3 border-b border-slate-800/80 pb-4">
        <div className="flex h-10 w-10 items-center justify-center rounded-xl border border-amber-400/30 bg-amber-400/10 text-amber-300">
          <Trophy className="h-5 w-5" />
        </div>
        <div>
          <h1 className="font-display text-xl font-bold text-white">Fan Leaderboard</h1>
          <p className="text-xs text-slate-400">
            Ranked by total prediction points and over-by-over accuracy
          </p>
        </div>
      </div>

      <LeaderboardPanel
        entries={entries}
        loading={loading}
        error={error}
        onRetry={() => void load()}
      />
    </div>
  )
}
