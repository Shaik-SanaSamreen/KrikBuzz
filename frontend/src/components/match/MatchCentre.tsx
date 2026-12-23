import { Activity, CircleDot, Flame, Radio, RefreshCw, Shield } from 'lucide-react'
import type { BallOutcomeType, MatchCentreData } from '../../types/cricket'
import { EmptyState, ErrorBanner, LoadingBlock } from '../common/StateFeedback'

interface MatchCentreProps {
  match: MatchCentreData | null
  loading: boolean
  error: string | null
  onRetry: () => void
}

function getBallBadgeStyle(type: BallOutcomeType): string {
  switch (type) {
    case 'six':
      return 'border-amber-400/60 bg-amber-400/20 text-amber-300 shadow-[0_0_12px_rgba(251,191,36,0.2)]'
    case 'four':
      return 'border-emerald-400/60 bg-emerald-500/20 text-emerald-300'
    case 'wicket':
      return 'border-rose-500/60 bg-rose-500/20 text-rose-300'
    case 'extra':
      return 'border-violet-400/50 bg-violet-500/15 text-violet-300'
    case 'run':
      return 'border-slate-700 bg-slate-800/90 text-slate-100'
    case 'dot':
    default:
      return 'border-slate-800 bg-slate-900/90 text-slate-400'
  }
}

export function MatchCentre({ match, loading, error, onRetry }: MatchCentreProps) {
  return (
    <section
      aria-labelledby="match-centre-heading"
      className="overflow-hidden rounded-2xl border border-slate-800/90 bg-gradient-to-b from-[#0D1528] to-[#080D1B] shadow-xl shadow-black/40"
    >
      {/* Broadcast Top Strip */}
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 bg-slate-950/60 px-5 py-3.5">
        <div className="flex items-center gap-2.5">
          {match?.status === 'live' ? (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-500/40 bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-bold tracking-wider text-emerald-300 uppercase">
              <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-emerald-400" />
              Live
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded-full border border-slate-700 bg-slate-900 px-2.5 py-0.5 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
              <Radio className="h-3 w-3 text-slate-500" />
              {match ? match.status : 'Awaiting Feed'}
            </span>
          )}
          <h1 id="match-centre-heading" className="font-display text-sm font-bold text-white sm:text-base">
            {match ? match.title : 'Match Centre'}
          </h1>
          {match?.seriesName ? (
            <span className="hidden text-xs text-slate-400 sm:inline">• {match.seriesName}</span>
          ) : null}
        </div>

        <div className="flex items-center gap-3 text-xs text-slate-400">
          {match?.inningsLabel ? (
            <span className="rounded-md border border-amber-400/25 bg-amber-400/10 px-2 py-0.5 font-medium text-amber-300">
              {match.inningsLabel}
            </span>
          ) : null}
          <button
            type="button"
            onClick={onRetry}
            aria-label="Refresh match centre"
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900/80 px-2.5 py-1 text-xs font-medium text-slate-300 transition hover:border-slate-700 hover:text-white"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin text-emerald-400' : ''}`} />
            <span>Sync</span>
          </button>
        </div>
      </div>

      <div className="p-5 sm:p-6">
        {loading ? (
          <LoadingBlock label="Connecting to live match feed..." rows={4} />
        ) : error ? (
          <div className="space-y-4">
            <ErrorBanner message={error} onRetry={onRetry} />
            <EmptyState
              icon={<Activity className="h-5 w-5 text-emerald-400" />}
              title="Match feed unavailable"
              description="Live match endpoints will populate this scorecard automatically once connected."
            />
          </div>
        ) : !match ? (
          <div className="space-y-6">
            {/* Clean broadcast skeleton layout showing exact structure without fake scores */}
            <div className="grid gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-slate-800/80 bg-slate-950/50 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                    Batting Team
                  </span>
                  <span className="font-mono text-xs text-slate-500">--.- ov</span>
                </div>
                <div className="mt-2 flex items-baseline justify-between">
                  <span className="font-display text-lg font-bold text-slate-300">Awaiting Team</span>
                  <span className="font-mono text-2xl font-bold tabular-nums text-slate-500">--/--</span>
                </div>
              </div>

              <div className="rounded-xl border border-slate-800/80 bg-slate-950/50 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold tracking-wider text-slate-500 uppercase">
                    Bowling Team
                  </span>
                  <span className="font-mono text-xs text-slate-500">--.- ov</span>
                </div>
                <div className="mt-2 flex items-baseline justify-between">
                  <span className="font-display text-lg font-bold text-slate-300">Awaiting Team</span>
                  <span className="font-mono text-2xl font-bold tabular-nums text-slate-500">--/--</span>
                </div>
              </div>
            </div>

            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-800/70 bg-slate-900/40 px-4 py-3">
                <div className="text-[11px] font-medium tracking-wider text-slate-500 uppercase">
                  Innings &amp; Overs
                </div>
                <div className="mt-1 font-mono text-sm font-semibold text-slate-400">--</div>
              </div>
              <div className="rounded-xl border border-slate-800/70 bg-slate-900/40 px-4 py-3">
                <div className="text-[11px] font-medium tracking-wider text-slate-500 uppercase">
                  Current Run Rate
                </div>
                <div className="mt-1 font-mono text-sm font-semibold text-slate-400">--.--</div>
              </div>
              <div className="rounded-xl border border-slate-800/70 bg-slate-900/40 px-4 py-3">
                <div className="text-[11px] font-medium tracking-wider text-slate-500 uppercase">
                  Current Over
                </div>
                <div className="mt-1.5 flex items-center gap-1.5">
                  {Array.from({ length: 6 }).map((_, idx) => (
                    <span
                      key={idx}
                      className="flex h-6 w-6 items-center justify-center rounded-full border border-slate-800 bg-slate-950 font-mono text-[10px] text-slate-600"
                    >
                      •
                    </span>
                  ))}
                </div>
              </div>
            </div>

            <EmptyState
              icon={<Radio className="h-5 w-5 text-emerald-400" />}
              title="No active match stream"
              description="When a live fixture is active on the backend, team scores, current over balls, batters, and bowler stats will appear here in real time."
            />
          </div>
        ) : (
          <div className="space-y-6">
            {/* Team Scorecards */}
            <div className="grid gap-4 md:grid-cols-2">
              {[match.homeTeam, match.awayTeam].map((team) => (
                <div
                  key={team.id}
                  className={`rounded-xl border p-4 transition ${
                    team.isBatting
                      ? 'border-emerald-500/40 bg-emerald-950/20 shadow-inner shadow-emerald-500/5'
                      : 'border-slate-800/80 bg-slate-950/50'
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <div className="flex items-center gap-2">
                      <span className="rounded-md border border-slate-700 bg-slate-900 px-2 py-0.5 font-mono text-xs font-bold text-slate-200">
                        {team.shortName}
                      </span>
                      {team.isBatting ? (
                        <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-400">
                          <Flame className="h-3 w-3" /> Batting
                        </span>
                      ) : null}
                    </div>
                    <span className="font-mono text-xs tabular-nums text-slate-400">
                      {team.overs} ov
                    </span>
                  </div>

                  <div className="mt-3 flex items-baseline justify-between gap-2">
                    <h2 className="font-display text-lg font-bold text-white">{team.name}</h2>
                    <div className="font-mono text-2xl font-bold tracking-tight tabular-nums text-white sm:text-3xl">
                      {team.runs}
                      <span className="text-slate-400">/{team.wickets}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Match Metrics & Current Over */}
            <div className="grid gap-3 sm:grid-cols-3">
              <div className="rounded-xl border border-slate-800/80 bg-slate-950/50 px-4 py-3">
                <div className="text-[11px] font-medium tracking-wider text-slate-400 uppercase">
                  Match Status
                </div>
                <p className="mt-1 text-sm font-medium text-emerald-300">{match.statusText}</p>
              </div>

              <div className="rounded-xl border border-slate-800/80 bg-slate-950/50 px-4 py-3">
                <div className="text-[11px] font-medium tracking-wider text-slate-400 uppercase">
                  Run Rate
                </div>
                <div className="mt-1 flex items-baseline gap-3 font-mono text-sm font-semibold tabular-nums text-white">
                  <span>CRR: {match.runRate.toFixed(2)}</span>
                  {match.requiredRunRate != null ? (
                    <span className="text-amber-300">RRR: {match.requiredRunRate.toFixed(2)}</span>
                  ) : null}
                </div>
              </div>

              <div className="rounded-xl border border-slate-800/80 bg-slate-950/50 px-4 py-3">
                <div className="text-[11px] font-medium tracking-wider text-slate-400 uppercase">
                  Over {match.currentOverNumber}
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  {Array.from({ length: 6 }).map((_, idx) => {
                    const ball = match.currentOverBalls[idx]
                    return ball ? (
                      <span
                        key={`ball-${idx}-${ball.ballNumber}`}
                        className={`flex h-7 min-w-7 items-center justify-center rounded-full border px-1.5 font-mono text-xs font-bold ${getBallBadgeStyle(ball.type)}`}
                      >
                        {ball.label}
                      </span>
                    ) : (
                      <span
                        key={`empty-${idx}`}
                        className="flex h-7 w-7 items-center justify-center rounded-full border border-slate-800 bg-slate-900/70 font-mono text-xs text-slate-600"
                      >
                        •
                      </span>
                    )
                  })}
                </div>
              </div>
            </div>

            {/* Batting & Bowling Strip */}
            <div className="grid gap-4 lg:grid-cols-3">
              <div className="overflow-x-auto rounded-xl border border-slate-800/80 bg-slate-950/50 lg:col-span-2">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800/80 text-[11px] tracking-wider text-slate-400 uppercase">
                    <tr>
                      <th className="px-4 py-2.5 font-semibold">Batters</th>
                      <th className="px-3 py-2.5 text-right font-semibold">R</th>
                      <th className="px-3 py-2.5 text-right font-semibold">B</th>
                      <th className="px-3 py-2.5 text-right font-semibold">4s</th>
                      <th className="px-3 py-2.5 text-right font-semibold">6s</th>
                      <th className="px-4 py-2.5 text-right font-semibold">SR</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {match.batters.length === 0 ? (
                      <tr>
                        <td colSpan={6} className="px-4 py-4 text-center text-slate-500">
                          No active batters at the crease.
                        </td>
                      </tr>
                    ) : (
                      match.batters.map((batter) => (
                        <tr key={batter.id} className="hover:bg-slate-900/40">
                          <td className="px-4 py-2.5 font-medium text-white">
                            <span className="inline-flex items-center gap-1.5">
                              {batter.name}
                              {batter.isStriker ? (
                                <CircleDot className="h-3 w-3 text-emerald-400" aria-label="On strike" />
                              ) : null}
                            </span>
                          </td>
                          <td className="px-3 py-2.5 text-right font-mono font-bold tabular-nums text-white">
                            {batter.runs}
                          </td>
                          <td className="px-3 py-2.5 text-right font-mono tabular-nums text-slate-400">
                            {batter.balls}
                          </td>
                          <td className="px-3 py-2.5 text-right font-mono tabular-nums text-slate-300">
                            {batter.fours}
                          </td>
                          <td className="px-3 py-2.5 text-right font-mono tabular-nums text-amber-300">
                            {batter.sixes}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono tabular-nums text-slate-300">
                            {batter.strikeRate.toFixed(1)}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>

              <div className="rounded-xl border border-slate-800/80 bg-slate-950/50 p-4">
                <div className="flex items-center justify-between border-b border-slate-800/80 pb-2">
                  <span className="text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
                    Current Bowler
                  </span>
                  <Shield className="h-3.5 w-3.5 text-emerald-400" />
                </div>
                {match.currentBowler ? (
                  <div className="mt-3 space-y-3">
                    <div className="font-display text-sm font-bold text-white">
                      {match.currentBowler.name}
                    </div>
                    <div className="grid grid-cols-5 gap-2 text-center font-mono text-xs tabular-nums">
                      <div>
                        <div className="text-[10px] text-slate-500">O</div>
                        <div className="mt-0.5 font-semibold text-slate-200">
                          {match.currentBowler.overs}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">M</div>
                        <div className="mt-0.5 font-semibold text-slate-200">
                          {match.currentBowler.maidens}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">R</div>
                        <div className="mt-0.5 font-semibold text-slate-200">
                          {match.currentBowler.runsConceded}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">W</div>
                        <div className="mt-0.5 font-bold text-emerald-400">
                          {match.currentBowler.wickets}
                        </div>
                      </div>
                      <div>
                        <div className="text-[10px] text-slate-500">ECON</div>
                        <div className="mt-0.5 font-semibold text-amber-300">
                          {match.currentBowler.economy.toFixed(2)}
                        </div>
                      </div>
                    </div>
                  </div>
                ) : (
                  <p className="mt-4 text-xs text-slate-500">No bowler assigned yet.</p>
                )}
              </div>
            </div>
          </div>
        )}
      </div>
    </section>
  )
}
