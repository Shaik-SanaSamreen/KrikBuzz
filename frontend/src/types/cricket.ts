export type MatchStatus = 'upcoming' | 'live' | 'innings_break' | 'completed' | 'delayed' | 'offline'

export interface AuthUser {
  id: string
  name: string
  email: string
  role: 'fan' | 'admin'
  created_at: string
}

export interface AuthResponse {
  token: string
  user: AuthUser
}

export interface ScoreboardSummary {
  match_id?: string
  innings_number: number
  batting_team: string
  bowling_team: string
  total_runs: number
  wickets: number
  legal_balls: number
  overs: string
  extras: number
  run_rate: number
}

export interface BackendMatch {
  id: string
  team_a: string
  team_b: string
  status: MatchStatus
  current_innings: number
  created_at: string
  updated_at: string
  scoreboard: ScoreboardSummary | null
}

export interface BackendBall {
  id: string
  match_id: string
  innings_id: string
  seq: number
  over_number: number
  ball_number: number
  batsman_runs: number
  extra_runs: number
  total_runs: number
  wicket: boolean
  wicket_type: string | null
  is_legal: boolean
  commentary: string
  created_at: string
}

export interface TeamScore {
  id: string
  name: string
  shortName: string
  runs: number
  wickets: number
  overs: string
  isBatting: boolean
}

export interface BatterStat {
  id: string
  name: string
  runs: number
  balls: number
  fours: number
  sixes: number
  strikeRate: number
  isStriker: boolean
}

export interface BowlerStat {
  id: string
  name: string
  overs: string
  maidens: number
  runsConceded: number
  wickets: number
  economy: number
}

export type BallOutcomeType = 'dot' | 'run' | 'four' | 'six' | 'wicket' | 'extra'

export interface CurrentOverBall {
  ballNumber: number
  label: string
  type: BallOutcomeType
}

export interface MatchCentreData {
  matchId: string
  title: string
  seriesName: string
  venue: string
  status: MatchStatus
  statusText: string
  inningsLabel: string
  runRate: number
  requiredRunRate?: number | null
  targetRuns?: number | null
  homeTeam: TeamScore
  awayTeam: TeamScore
  currentOverNumber: number
  currentOverBalls: CurrentOverBall[]
  batters: BatterStat[]
  currentBowler: BowlerStat | null
}

export interface BallCommentaryItem {
  id: string
  seq: number
  overBall: string
  runs: number
  type: BallOutcomeType
  bowlerName: string
  batterName: string
  description: string
  timestamp: string
}

export type PredictionBucket = '0-5' | '6-10' | '11+'

export interface PredictionWindow {
  inningsNumber: number
  targetOver: number | null
  isLocked: boolean
  lockReason?: string
  selectedBucket?: PredictionBucket | null
}

export interface LeaderboardEntry {
  rank: number
  userId: string
  username: string
  points: number
  accuracyPercent: number
  predictionsCount: number
}

export interface ChatMessage {
  id: string
  username: string
  content: string
  createdAt: string
}

export interface AskMatchExchange {
  id: string
  question: string
  answer: string
  createdAt: string
}

export interface HealthResponse {
  status: string
}
