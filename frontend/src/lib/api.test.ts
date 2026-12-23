import { describe, expect, it } from 'vitest'
import { getApiBaseUrl, getWebSocketUrl } from './api'

describe('api URL helpers', () => {
  it('builds /api base URL without duplicate slashes or /api suffixes', () => {
    const base = getApiBaseUrl()
    expect(base.endsWith('/api')).toBe(true)
    expect(base.endsWith('/api/api')).toBe(false)
  })

  it('builds WebSocket URL with matchId, since, and optional token', () => {
    const publicUrl = getWebSocketUrl('demo', 42)
    expect(publicUrl).toMatch(/^wss?:\/\//)
    expect(publicUrl).toContain('/ws?matchId=demo&since=42')
    expect(publicUrl).not.toContain('token=')

    const authedUrl = getWebSocketUrl('demo', 7, 'abc.def.ghi')
    expect(authedUrl).toContain('matchId=demo')
    expect(authedUrl).toContain('since=7')
    expect(authedUrl).toContain('token=abc.def.ghi')
  })
})
