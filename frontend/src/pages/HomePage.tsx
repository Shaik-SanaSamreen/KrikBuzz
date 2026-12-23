import axios from 'axios'
import { Bell, BellOff, Sparkles, WifiOff } from 'lucide-react'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { AskMatchPanel } from '../components/ai/AskMatchPanel'
import { FanChatPanel } from '../components/chat/FanChatPanel'
import { LeaderboardPanel } from '../components/leaderboard/LeaderboardPanel'
import { BallByBallCommentary } from '../components/match/BallByBallCommentary'
import { MatchCentre } from '../components/match/MatchCentre'
import { PredictionsPanel } from '../components/predictions/PredictionsPanel'
import { AUTH_TOKEN_KEY, getWebSocketUrl } from '../lib/api'
import {
  classifyBallOutcome,
  extractApiError,
  fetchChatMessages,
  fetchLeaderboard,
  fetchMatchBalls,
  fetchMatches,
  toCommentaryItem,
} from '../services/matchApi'
import type {
  BackendBall,
  BackendMatch,
  ChatMessage,
  CurrentOverBall,
  LeaderboardEntry,
  MatchCentreData,
  PredictionWindow,
  ScoreboardSummary,
} from '../types/cricket'

function isNotFound(err: unknown): boolean {
  return axios.isAxiosError(err) && err.response?.status === 404
}

function buildShortName(name: string): string {
  const words = name.trim().split(/\s+/)
  if (words.length >= 2) return (words[0][0] + words[1][0]).toUpperCase()
  return name.slice(0, 3).toUpperCase()
}

function toBallLabel(ball: BackendBall): string {
  if (ball.wicket) return 'W'
  if (!ball.is_legal) return `${ball.total_runs}E`
  return String(ball.total_runs)
}

function buildMatchCentreData(
  backendMatch: BackendMatch | null,
  scoreboardOverride: ScoreboardSummary | null,
  balls: BackendBall[],
): MatchCentreData | null {
  if (!backendMatch) return null
  const sb = scoreboardOverride ?? backendMatch.scoreboard

  const currentInnings = sb?.innings_number ?? backendMatch.current_innings
  const battingTeamName = sb?.batting_team ?? backendMatch.team_a
  const currentOverNumber = sb ? Math.floor(sb.legal_balls / 6) + 1 : 1

  const currentOverBalls: CurrentOverBall[] = balls
    .filter((b) => b.over_number === currentOverNumber)
    .slice(-6)
    .map((b) => ({
      ballNumber: b.seq,
      label: toBallLabel(b),
      type: classifyBallOutcome(b),
    }))

  return {
    matchId: backendMatch.id,
    title: `${backendMatch.team_a} vs ${backendMatch.team_b}`,
    seriesName: backendMatch.id === 'demo' ? 'Simulated Live Match' : 'Krikbuzz Series',
    venue: 'Broadcast Match Centre',
    status: backendMatch.status,
    statusText:
      sb != null
        ? `${battingTeamName} ${sb.total_runs}/${sb.wickets} (${sb.overs} ov)`
        : `Match ${backendMatch.status}`,
    inningsLabel: `Innings ${currentInnings}`,
    runRate: sb?.run_rate ?? 0,
    homeTeam: {
      id: 'team-a',
      name: backendMatch.team_a,
      shortName: buildShortName(backendMatch.team_a),
      runs: battingTeamName === backendMatch.team_a && sb ? sb.total_runs : 0,
      wickets: battingTeamName === backendMatch.team_a && sb ? sb.wickets : 0,
      overs: battingTeamName === backendMatch.team_a && sb ? sb.overs : '0.0',
      isBatting: battingTeamName === backendMatch.team_a,
    },
    awayTeam: {
      id: 'team-b',
      name: backendMatch.team_b,
      shortName: buildShortName(backendMatch.team_b),
      runs: battingTeamName === backendMatch.team_b && sb ? sb.total_runs : 0,
      wickets: battingTeamName === backendMatch.team_b && sb ? sb.wickets : 0,
      overs: battingTeamName === backendMatch.team_b && sb ? sb.overs : '0.0',
      isBatting: battingTeamName === backendMatch.team_b,
    },
    currentOverNumber,
    currentOverBalls,
    batters: [],
    currentBowler: null,
  }
}

const OFFLINE_SNAPSHOT_KEY = 'krikbuzz_offline_snapshot'

interface OfflineSnapshot {
  backendMatch: BackendMatch
  scoreboard: ScoreboardSummary | null
  balls: BackendBall[]
  savedAt: string
}

function readOfflineSnapshot(): OfflineSnapshot | null {
  try {
    const raw = localStorage.getItem(OFFLINE_SNAPSHOT_KEY)
    if (!raw) return null
    return JSON.parse(raw) as OfflineSnapshot
  } catch {
    return null
  }
}

export function HomePage() {
  const [backendMatch, setBackendMatch] = useState<BackendMatch | null>(null)
  const [scoreboard, setScoreboard] = useState<ScoreboardSummary | null>(null)
  const [matchLoading, setMatchLoading] = useState(true)
  const [matchError, setMatchError] = useState<string | null>(null)
  const [offlineSavedAt, setOfflineSavedAt] = useState<string | null>(null)

  const [balls, setBalls] = useState<BackendBall[]>([])
  const [commentaryLoading, setCommentaryLoading] = useState(false)
  const [commentaryError, setCommentaryError] = useState<string | null>(null)

  const [inningsSummary, setInningsSummary] = useState<{
    inningsNumber: number
    highlights: string[]
  } | null>(null)

  const [wicketAlertsEnabled, setWicketAlertsEnabled] = useState<boolean>(
    () => typeof window !== 'undefined' && 'Notification' in window && Notification.permission === 'granted',
  )

  const [leaderboard, setLeaderboard] = useState<LeaderboardEntry[]>([])
  const [leaderboardLoading, setLeaderboardLoading] = useState(false)
  const [leaderboardError, setLeaderboardError] = useState<string | null>(null)

  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([])
  const [chatLoading, setChatLoading] = useState(false)
  const [chatError, setChatError] = useState<string | null>(null)

  const lastSeqRef = useRef(0)
  const wicketAlertsRef = useRef(wicketAlertsEnabled)
  wicketAlertsRef.current = wicketAlertsEnabled

  const handleToggleWicketAlerts = async () => {
    if (!('Notification' in window)) return
    if (wicketAlertsEnabled) {
      setWicketAlertsEnabled(false)
      return
    }
    const permission =
      Notification.permission === 'granted'
        ? 'granted'
        : await Notification.requestPermission()
    setWicketAlertsEnabled(permission === 'granted')
  }

  const loadMatches = useCallback(async () => {
    setMatchLoading(true)
    setMatchError(null)
    try {
      const matches = await fetchMatches()
      const selected = matches.find((m) => m.id === 'demo') ?? matches[0] ?? null
      setBackendMatch(selected)
      setScoreboard(selected?.scoreboard ?? null)
      setOfflineSavedAt(null)
    } catch (err) {
      if (isNotFound(err)) {
        setBackendMatch(null)
      } else {
        const cached = readOfflineSnapshot()
        if (cached) {
          setBackendMatch(cached.backendMatch)
          setScoreboard(cached.scoreboard)
          setBalls(cached.balls)
          setOfflineSavedAt(cached.savedAt)
        } else {
          setMatchError(extractApiError(err, 'Unable to load live matches.'))
        }
      }
    } finally {
      setMatchLoading(false)
    }
  }, [])

  const loadLeaderboard = useCallback(async (matchId: string) => {
    setLeaderboardLoading(true)
    setLeaderboardError(null)
    try {
      const rows = await fetchLeaderboard(matchId)
      setLeaderboard(rows)
    } catch (err) {
      if (!isNotFound(err)) {
        setLeaderboardError(extractApiError(err, 'Unable to load leaderboard.'))
      }
    } finally {
      setLeaderboardLoading(false)
    }
  }, [])

  const loadMatchStreams = useCallback(async (matchId: string) => {
    setCommentaryLoading(true)
    setCommentaryError(null)
    setChatLoading(true)
    setChatError(null)

    const [ballsRes, chatRes] = await Promise.allSettled([
      fetchMatchBalls(matchId, 0),
      fetchChatMessages(matchId),
    ])

    if (ballsRes.status === 'fulfilled') {
      setBalls(ballsRes.value)
      const maxSeq = ballsRes.value.reduce((acc, b) => Math.max(acc, b.seq), 0)
      lastSeqRef.current = maxSeq
    } else if (!isNotFound(ballsRes.reason)) {
      setCommentaryError(extractApiError(ballsRes.reason, 'Unable to load ball commentary.'))
    }
    setCommentaryLoading(false)

    if (chatRes.status === 'fulfilled') {
      setChatMessages(chatRes.value)
    } else if (!isNotFound(chatRes.reason)) {
      setChatError(extractApiError(chatRes.reason, 'Unable to load fan chat.'))
    }
    setChatLoading(false)
  }, [])

  useEffect(() => {
    void loadMatches()
  }, [loadMatches])

  const matchId = backendMatch?.id ?? null

  useEffect(() => {
    if (!matchId) {
      setBalls([])
      setChatMessages([])
      setLeaderboard([])
      lastSeqRef.current = 0
      return
    }
    void loadMatchStreams(matchId)
    void loadLeaderboard(matchId)
  }, [matchId, loadMatchStreams, loadLeaderboard])

  // Persist latest live scorecard snapshot for offline PWA viewing
  useEffect(() => {
    if (!backendMatch || offlineSavedAt) return
    try {
      const snapshot: OfflineSnapshot = {
        backendMatch,
        scoreboard,
        balls: balls.slice(-30),
        savedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      }
      localStorage.setItem(OFFLINE_SNAPSHOT_KEY, JSON.stringify(snapshot))
    } catch {
      // Ignore storage quota errors
    }
  }, [backendMatch, scoreboard, balls, offlineSavedAt])

  // WebSocket subscription with ordered reconnect replay (?since=<lastSeq>)
  useEffect(() => {
    if (!matchId) return
    const token = localStorage.getItem(AUTH_TOKEN_KEY)

    let active = true
    let socket: WebSocket | null = null
    let reconnectTimer: number | null = null

    const connect = () => {
      if (!active) return
      const wsUrl = getWebSocketUrl(matchId, lastSeqRef.current, token)
      socket = new WebSocket(wsUrl)

      socket.onmessage = (event) => {
        try {
          const payload = JSON.parse(event.data) as {
            type?: string
            seq?: number
            ball?: BackendBall
            scoreboard?: ScoreboardSummary
            ball_id?: string
            commentary?: string
            innings_number?: number
            highlights?: string[]
            message?: { id: string; username: string; text: string; created_at: string }
          }

          if (payload.type === 'ball' && payload.ball) {
            const incoming = payload.ball
            if (incoming.seq > lastSeqRef.current) {
              const isNewWicket = incoming.wicket && lastSeqRef.current > 0
              lastSeqRef.current = incoming.seq
              setBalls((prev) => {
                if (prev.some((b) => b.seq === incoming.seq)) return prev
                return [...prev, incoming]
              })
              if (
                isNewWicket &&
                wicketAlertsRef.current &&
                'Notification' in window &&
                Notification.permission === 'granted'
              ) {
                new Notification('WICKET! — Krikbuzz Live', {
                  body: `${incoming.over_number}.${incoming.ball_number}: ${incoming.commentary}`,
                  icon: '/favicon.svg',
                })
              }
            }
            if (payload.scoreboard) {
              setScoreboard(payload.scoreboard)
            }
          } else if (
            payload.type === 'innings_summary' &&
            payload.innings_number != null &&
            Array.isArray(payload.highlights)
          ) {
            setInningsSummary({
              inningsNumber: payload.innings_number,
              highlights: payload.highlights,
            })
          } else if (payload.type === 'commentary_update' && payload.ball_id && payload.commentary) {
            setBalls((prev) =>
              prev.map((b) =>
                b.id === payload.ball_id ? { ...b, commentary: payload.commentary! } : b,
              ),
            )
          } else if (payload.type === 'chat' && payload.message) {
            const msg = payload.message
            setChatMessages((prev) => {
              if (prev.some((m) => m.id === msg.id)) return prev
              return [
                ...prev,
                {
                  id: msg.id,
                  username: msg.username,
                  content: msg.text,
                  createdAt: new Date(msg.created_at).toLocaleTimeString([], {
                    hour: '2-digit',
                    minute: '2-digit',
                  }),
                },
              ]
            })
          }
        } catch {
          // Ignore malformed WS payloads
        }
      }

      socket.onclose = () => {
        if (active) {
          reconnectTimer = window.setTimeout(connect, 3000)
        }
      }
    }

    connect()

    return () => {
      active = false
      if (reconnectTimer !== null) window.clearTimeout(reconnectTimer)
      if (socket && socket.readyState <= WebSocket.OPEN) {
        socket.close()
      }
    }
  }, [matchId])

  const matchCentreData = useMemo(
    () => buildMatchCentreData(backendMatch, scoreboard, balls),
    [backendMatch, scoreboard, balls],
  )

  const commentaryItems = useMemo(
    () => [...balls].reverse().map(toCommentaryItem),
    [balls],
  )

  const predictionWindow = useMemo<PredictionWindow | null>(() => {
    if (!backendMatch) return null
    const sb = scoreboard ?? backendMatch.scoreboard
    const currentInnings = sb?.innings_number ?? backendMatch.current_innings
    const currentOver = sb ? Math.floor(sb.legal_balls / 6) + 1 : 1
    // Next over is always unlocked for predictions before its first ball is bowled
    return {
      inningsNumber: currentInnings,
      targetOver: currentOver + 1,
      isLocked: false,
    }
  }, [backendMatch, scoreboard])

  return (
    <div className="space-y-6">
      {/* Offline banner + Wicket Push Alert Toggle */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        {offlineSavedAt ? (
          <div
            role="status"
            className="inline-flex items-center gap-2 rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2 text-xs font-medium text-amber-200"
          >
            <WifiOff className="h-3.5 w-3.5 text-amber-400" />
            <span>Offline mode — showing last cached scorecard from {offlineSavedAt}</span>
          </div>
        ) : (
          <div />
        )}

        {typeof window !== 'undefined' && 'Notification' in window ? (
          <button
            type="button"
            onClick={() => void handleToggleWicketAlerts()}
            aria-pressed={wicketAlertsEnabled}
            className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-semibold transition focus-visible:outline-2 focus-visible:outline-emerald-400 ${
              wicketAlertsEnabled
                ? 'border-emerald-500/40 bg-emerald-500/15 text-emerald-300'
                : 'border-slate-800 bg-slate-900/80 text-slate-300 hover:border-slate-700 hover:text-white'
            }`}
          >
            {wicketAlertsEnabled ? (
              <Bell className="h-3.5 w-3.5 text-emerald-400" />
            ) : (
              <BellOff className="h-3.5 w-3.5 text-slate-400" />
            )}
            <span>{wicketAlertsEnabled ? 'Wicket Alerts On' : 'Enable Wicket Alerts'}</span>
          </button>
        ) : null}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="space-y-6 lg:col-span-8">
          <MatchCentre
            match={matchCentreData}
            loading={matchLoading}
            error={matchError}
            onRetry={() => void loadMatches()}
          />

          {inningsSummary ? (
            <section
              aria-label="Innings summary highlights"
              className="rounded-2xl border border-amber-400/25 bg-gradient-to-r from-[#11182C] to-[#0B1120] p-5 shadow-lg shadow-black/30"
            >
              <div className="flex items-center gap-2 text-sm font-bold text-amber-300">
                <Sparkles className="h-4 w-4" />
                <span>Innings {inningsSummary.inningsNumber} — 3 AI Highlights</span>
              </div>
              <ul className="mt-3 space-y-1.5 text-xs leading-relaxed text-slate-200">
                {inningsSummary.highlights.map((line, i) => (
                  <li key={i} className="flex items-start gap-2">
                    <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-400" />
                    <span>{line}</span>
                  </li>
                ))}
              </ul>
            </section>
          ) : null}

          <BallByBallCommentary
            deliveries={commentaryItems}
            loading={commentaryLoading}
            error={commentaryError}
            onRetry={() => {
              if (matchId) void loadMatchStreams(matchId)
            }}
          />
        </div>

        <div className="space-y-6 lg:col-span-4">
          <PredictionsPanel matchId={matchId} predictionWindow={predictionWindow} />
          <AskMatchPanel matchId={matchId} />
          <FanChatPanel
            matchId={matchId}
            messages={chatMessages}
            loading={chatLoading}
            error={chatError}
            onRetry={() => {
              if (matchId) void loadMatchStreams(matchId)
            }}
            onMessageSent={(msg) =>
              setChatMessages((prev) => (prev.some((m) => m.id === msg.id) ? prev : [...prev, msg]))
            }
          />
          <LeaderboardPanel
            entries={leaderboard}
            loading={leaderboardLoading}
            error={leaderboardError}
            onRetry={() => {
              if (matchId) void loadLeaderboard(matchId)
            }}
          />
        </div>
      </div>
    </div>
  )
}
