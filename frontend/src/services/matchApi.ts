import axios from 'axios'
import { apiClient } from '../lib/api'
import type {
  AskMatchExchange,
  AuthResponse,
  BackendBall,
  BackendMatch,
  BallCommentaryItem,
  BallOutcomeType,
  ChatMessage,
  HealthResponse,
  LeaderboardEntry,
  PredictionBucket,
} from '../types/cricket'

export function extractApiError(error: unknown, fallbackMessage: string): string {
  if (axios.isAxiosError(error)) {
    if (error.response) {
      const detail = (error.response.data as { detail?: string } | undefined)?.detail
      if (detail) return detail
      if (error.response.status === 404) {
        return 'Endpoint or match resource not found.'
      }
      return `Request failed with status ${error.response.status}.`
    }
    if (error.request) {
      return 'Unable to reach the backend server. Ensure FastAPI is running.'
    }
  }
  return fallbackMessage
}

export function classifyBallOutcome(ball: BackendBall): BallOutcomeType {
  if (ball.wicket) return 'wicket'
  if (!ball.is_legal || ball.extra_runs > 0) return 'extra'
  if (ball.batsman_runs === 6) return 'six'
  if (ball.batsman_runs === 4) return 'four'
  if (ball.total_runs === 0) return 'dot'
  return 'run'
}

export function toCommentaryItem(ball: BackendBall): BallCommentaryItem {
  return {
    id: ball.id,
    seq: ball.seq,
    overBall: `${ball.over_number}.${ball.ball_number}`,
    runs: ball.total_runs,
    type: classifyBallOutcome(ball),
    bowlerName: 'Attack',
    batterName: 'Crease',
    description: ball.commentary,
    timestamp: new Date(ball.created_at).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
    }),
  }
}

export async function checkHealth(): Promise<HealthResponse> {
  const { data } = await apiClient.get<HealthResponse>('/health')
  return data
}

export async function fetchMatches(): Promise<BackendMatch[]> {
  const { data } = await apiClient.get<BackendMatch[]>('/matches')
  return data
}

export async function fetchMatchBalls(matchId: string, since = 0): Promise<BackendBall[]> {
  const { data } = await apiClient.get<{ balls: BackendBall[] }>(`/matches/${matchId}/balls`, {
    params: { since },
  })
  return data.balls
}

export async function submitOverPrediction(
  matchId: string,
  innings: number,
  over: number,
  bucket: PredictionBucket,
): Promise<unknown> {
  const { data } = await apiClient.post(`/matches/${matchId}/predictions`, {
    innings,
    over,
    bucket,
  })
  return data
}

export async function fetchLeaderboard(matchId: string): Promise<LeaderboardEntry[]> {
  const { data } = await apiClient.get<
    Array<{
      rank: number
      user_id: string
      name: string
      points: number
      scored_predictions: number
      accuracy_percent: number
    }>
  >(`/matches/${matchId}/leaderboard`)

  return data.map((row) => ({
    rank: row.rank,
    userId: row.user_id,
    username: row.name,
    points: row.points,
    accuracyPercent: row.accuracy_percent,
    predictionsCount: row.scored_predictions,
  }))
}

export async function fetchChatMessages(matchId: string): Promise<ChatMessage[]> {
  const { data } = await apiClient.get<
    Array<{
      id: string
      username: string
      text: string
      created_at: string
    }>
  >(`/matches/${matchId}/chat`)

  return data.map((msg) => ({
    id: msg.id,
    username: msg.username,
    content: msg.text,
    createdAt: new Date(msg.created_at).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    }),
  }))
}

export async function postChatMessage(matchId: string, text: string): Promise<ChatMessage> {
  const { data } = await apiClient.post<{
    id: string
    username: string
    text: string
    created_at: string
  }>(`/matches/${matchId}/chat`, { text })

  return {
    id: data.id,
    username: data.username,
    content: data.text,
    createdAt: new Date(data.created_at).toLocaleTimeString([], {
      hour: '2-digit',
      minute: '2-digit',
    }),
  }
}

export async function askMatchAssistant(
  matchId: string | null,
  question: string,
): Promise<AskMatchExchange> {
  const targetMatch = matchId ?? 'demo'
  const { data } = await apiClient.post<{ answer: string }>(`/matches/${targetMatch}/ask`, {
    question,
  })
  return {
    id: crypto.randomUUID(),
    question,
    answer: data.answer,
    createdAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
  }
}

export async function submitAuthRequest(
  mode: 'login' | 'signup',
  payload: { email: string; password: string; name?: string },
): Promise<AuthResponse> {
  const endpoint = mode === 'login' ? '/auth/login' : '/auth/signup'
  const { data } = await apiClient.post<AuthResponse>(endpoint, payload)
  return data
}
