import axios from 'axios'

const rawBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? 'http://127.0.0.1:8001').replace(/\/+$/, '')
const apiOrigin = rawBaseUrl.endsWith('/api') ? rawBaseUrl.slice(0, -4) : rawBaseUrl
const apiBaseUrl = `${apiOrigin}/api`

export const AUTH_TOKEN_KEY = 'krikbuzz_auth_token'
export const AUTH_USER_KEY = 'krikbuzz_auth_user'

export const apiClient = axios.create({
  baseURL: apiBaseUrl,
  timeout: 10000,
  headers: {
    'Content-Type': 'application/json',
  },
})

apiClient.interceptors.request.use((config) => {
  const token = localStorage.getItem(AUTH_TOKEN_KEY)
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

export function getApiBaseUrl(): string {
  return apiBaseUrl
}

export function getWebSocketUrl(matchId: string, since: number, token?: string | null): string {
  const wsOrigin = apiOrigin.replace(/^http/i, 'ws')
  const params = new URLSearchParams({
    matchId,
    since: String(since),
  })
  if (token) {
    params.set('token', token)
  }
  return `${wsOrigin}/ws?${params.toString()}`
}
