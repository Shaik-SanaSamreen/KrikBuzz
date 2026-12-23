import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as matchApi from '../../services/matchApi'
import { PredictionsPanel } from './PredictionsPanel'

vi.mock('../../services/matchApi', async () => {
  const actual = await vi.importActual<typeof import('../../services/matchApi')>(
    '../../services/matchApi',
  )
  return {
    ...actual,
    submitOverPrediction: vi.fn(),
  }
})

describe('PredictionsPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('locks bucket radios when predictionWindow is locked or missing', () => {
    render(<PredictionsPanel matchId="demo" predictionWindow={null} />)
    expect(screen.getByText('Locked')).toBeInTheDocument()
    for (const radio of screen.getAllByRole('radio')) {
      expect(radio).toBeDisabled()
    }
  })

  it('allows selecting a bucket and submitting when unlocked', async () => {
    vi.mocked(matchApi.submitOverPrediction).mockResolvedValueOnce({
      id: 'pred-1',
      user_id: 'u1',
      match_id: 'demo',
      innings_number: 1,
      over_number: 4,
      bucket: '6-10',
      points: null,
      created_at: new Date().toISOString(),
    })

    render(
      <PredictionsPanel
        matchId="demo"
        predictionWindow={{ inningsNumber: 1, targetOver: 4, isLocked: false }}
      />,
    )

    expect(screen.getByText('Unlocked')).toBeInTheDocument()
    const bucketBtn = screen.getByRole('radio', { name: /6–10 Runs/i })
    await userEvent.click(bucketBtn)
    expect(bucketBtn).toHaveAttribute('aria-checked', 'true')

    await userEvent.click(screen.getByRole('button', { name: /lock in 6-10 runs/i }))
    expect(matchApi.submitOverPrediction).toHaveBeenCalledWith('demo', 1, 4, '6-10')
    expect(await screen.findByText(/prediction locked in for over 4/i)).toBeInTheDocument()
  })
})
