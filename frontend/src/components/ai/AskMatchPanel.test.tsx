import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as matchApi from '../../services/matchApi'
import { AskMatchPanel } from './AskMatchPanel'

vi.mock('../../services/matchApi', async () => {
  const actual = await vi.importActual<typeof import('../../services/matchApi')>(
    '../../services/matchApi',
  )
  return {
    ...actual,
    askMatchAssistant: vi.fn(),
  }
})

describe('AskMatchPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('submits question and displays grounded AI answer', async () => {
    vi.mocked(matchApi.askMatchAssistant).mockResolvedValueOnce({
      id: 'a1',
      question: 'What is the score?',
      answer: 'India XI are 48/1 in 5.0 overs.',
      createdAt: '12:01',
    })

    render(<AskMatchPanel matchId="demo" />)
    await userEvent.type(
      screen.getByRole('textbox'),
      'What is the score?',
    )
    await userEvent.click(screen.getByRole('button', { name: /submit question to ai assistant/i }))

    expect(matchApi.askMatchAssistant).toHaveBeenCalledWith('demo', 'What is the score?')
    expect(await screen.findByText('India XI are 48/1 in 5.0 overs.')).toBeInTheDocument()
  })

  it('shows error banner when AI endpoint fails', async () => {
    vi.mocked(matchApi.askMatchAssistant).mockRejectedValueOnce(new Error('Provider timeout'))

    render(<AskMatchPanel matchId="demo" />)
    await userEvent.type(screen.getByRole('textbox'), 'Weather?')
    await userEvent.click(screen.getByRole('button', { name: /submit question to ai assistant/i }))

    expect(await screen.findByRole('alert')).toHaveTextContent(
      /temporarily unavailable/i,
    )
  })
})
