import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import type { MatchCentreData } from '../../types/cricket'
import { MatchCentre } from './MatchCentre'

const sampleMatch: MatchCentreData = {
  matchId: 'demo',
  title: 'India XI vs Australia XI',
  seriesName: 'Demo T20 Series',
  venue: 'Simulated Arena',
  status: 'live',
  statusText: 'Innings 1 in progress',
  inningsLabel: '1st Innings',
  runRate: 9.6,
  requiredRunRate: null,
  targetRuns: null,
  homeTeam: {
    id: 'ind',
    name: 'India XI',
    shortName: 'IND',
    runs: 48,
    wickets: 1,
    overs: '5.0',
    isBatting: true,
  },
  awayTeam: {
    id: 'aus',
    name: 'Australia XI',
    shortName: 'AUS',
    runs: 0,
    wickets: 0,
    overs: '0.0',
    isBatting: false,
  },
  currentOverNumber: 5,
  currentOverBalls: [
    { ballNumber: 1, label: '4', type: 'four' },
    { ballNumber: 2, label: 'W', type: 'wicket' },
  ],
  batters: [],
  currentBowler: null,
}

describe('MatchCentre', () => {
  it('shows loading state when connecting', () => {
    render(<MatchCentre match={null} loading={true} error={null} onRetry={vi.fn()} />)
    expect(screen.getByText(/Connecting to live match feed/i)).toBeInTheDocument()
  })

  it('shows error banner and triggers retry', async () => {
    const onRetry = vi.fn()
    render(
      <MatchCentre match={null} loading={false} error="Network offline" onRetry={onRetry} />,
    )
    expect(screen.getByText('Network offline')).toBeInTheDocument()
    await userEvent.click(screen.getByRole('button', { name: /refresh match centre/i }))
    expect(onRetry).toHaveBeenCalledTimes(1)
  })

  it('shows placeholder scoreboard without fake numeric scores when match is null', () => {
    render(<MatchCentre match={null} loading={false} error={null} onRetry={vi.fn()} />)
    expect(screen.getAllByText('--/--')).toHaveLength(2)
    expect(screen.getByText(/Awaiting Feed/i)).toBeInTheDocument()
  })

  it('renders live scoreboard details from backend match data', () => {
    render(<MatchCentre match={sampleMatch} loading={false} error={null} onRetry={vi.fn()} />)
    expect(screen.getByText('India XI vs Australia XI')).toBeInTheDocument()
    expect(screen.getByText('Live')).toBeInTheDocument()
    expect(screen.getByText((_content, el) => el?.tagName === 'DIV' && el.textContent === '48/1')).toBeInTheDocument()
    expect(screen.getByText('5.0 ov')).toBeInTheDocument()
    expect(screen.getByText('CRR: 9.60')).toBeInTheDocument()
  })
})
