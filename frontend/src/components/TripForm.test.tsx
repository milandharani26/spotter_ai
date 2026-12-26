import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { TripForm } from './TripForm'

function setup(props: Partial<Parameters<typeof TripForm>[0]> = {}) {
  const onSubmit = vi.fn()
  render(<TripForm onSubmit={onSubmit} isSubmitting={false} {...props} />)
  return { onSubmit, user: userEvent.setup() }
}

describe('TripForm', () => {
  it('starts prefilled with the heavy-load Chicago → St. Louis example', () => {
    setup()
    expect(screen.getByLabelText('Origin')).toHaveValue('Chicago, IL')
    expect(screen.getByLabelText('Destination')).toHaveValue('St. Louis, MO')
    expect(screen.getByLabelText('Load')).toHaveValue(45000)
    expect(screen.getByRole('radio', { name: '25 mi' })).toBeChecked()
  })

  it('submits a typed request', async () => {
    const { onSubmit, user } = setup()
    await user.click(screen.getByRole('radio', { name: '50 mi' }))
    await user.clear(screen.getByLabelText('Load'))
    await user.type(screen.getByLabelText('Load'), '20000')
    await user.click(screen.getByRole('button', { name: 'Plan route' }))

    expect(onSubmit).toHaveBeenCalledOnce()
    expect(onSubmit.mock.calls[0]![0]).toMatchObject({
      origin: 'Chicago, IL',
      destination: 'St. Louis, MO',
      load_lb: 20000,
      spacing_mi: 50,
    })
    expect(onSubmit.mock.calls[0]![0].departure).toMatch(/Z$/)
  })

  it('shows inline errors and does not submit invalid input', async () => {
    const { onSubmit, user } = setup()
    await user.clear(screen.getByLabelText('Origin'))
    await user.click(screen.getByRole('button', { name: 'Plan route' }))

    expect(onSubmit).not.toHaveBeenCalled()
    expect(screen.getByText('Enter an origin.')).toBeInTheDocument()
    expect(screen.getByLabelText('Origin')).toHaveAttribute('aria-invalid', 'true')
  })

  it('clears a field error as soon as the user edits it', async () => {
    const { user } = setup()
    await user.clear(screen.getByLabelText('Origin'))
    await user.click(screen.getByRole('button', { name: 'Plan route' }))
    await user.type(screen.getByLabelText('Origin'), 'Peoria, IL')
    expect(screen.queryByText('Enter an origin.')).not.toBeInTheDocument()
  })

  it('swaps origin and destination', async () => {
    const { user } = setup()
    await user.click(screen.getByRole('button', { name: 'Swap origin and destination' }))
    expect(screen.getByLabelText('Origin')).toHaveValue('St. Louis, MO')
    expect(screen.getByLabelText('Destination')).toHaveValue('Chicago, IL')
  })

  it('renders server-side field errors under the matching input', () => {
    setup({ externalErrors: { destination: 'Couldn’t find “Atlantis”.' } })
    expect(screen.getByLabelText('Destination')).toHaveAccessibleDescription(
      'Couldn’t find “Atlantis”.',
    )
  })

  it('disables the button while submitting', () => {
    setup({ isSubmitting: true })
    expect(screen.getByRole('button', { name: /Planning/ })).toBeDisabled()
  })
})
