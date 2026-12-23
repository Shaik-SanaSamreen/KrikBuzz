import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import * as matchApi from '../../services/matchApi'
import { FanChatPanel } from './FanChatPanel'

vi.mock('../../services/matchApi', async () => {
  const actual = await vi.importActual<typeof import('../../services/matchApi')>(
    '../../services/matchApi',
  )
  return {
    ...actual,
    postChatMessage: vi.fn(),
  }
})

describe('FanChatPanel', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('shows empty state and keeps send disabled for blank drafts', () => {
    render(
      <FanChatPanel
        matchId="demo"
        messages={[]}
        loading={false}
        error={null}
        onRetry={vi.fn()}
        onMessageSent={vi.fn()}
      />,
    )
    expect(screen.getByText('No messages yet')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /send chat message/i })).toBeDisabled()
  })

  it('sends a trimmed message and invokes onMessageSent', async () => {
    const onSent = vi.fn()
    const created = { id: 'm1', username: 'Fan', content: 'What a six!', createdAt: '12:00' }
    vi.mocked(matchApi.postChatMessage).mockResolvedValueOnce(created)

    render(
      <FanChatPanel
        matchId="demo"
        messages={[]}
        loading={false}
        error={null}
        onRetry={vi.fn()}
        onMessageSent={onSent}
      />,
    )

    await userEvent.type(screen.getByLabelText(/send a message to fan chat/i), '  What a six!  ')
    await userEvent.click(screen.getByRole('button', { name: /send chat message/i }))
    expect(matchApi.postChatMessage).toHaveBeenCalledWith('demo', 'What a six!')
    expect(onSent).toHaveBeenCalledWith(created)
  })
})
