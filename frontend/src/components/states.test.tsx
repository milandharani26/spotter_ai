import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { ApiError } from '../api/client'
import { ErrorState, Notices } from './states'

describe('ErrorState', () => {
  it('offers retry for transient errors', async () => {
    const onRetry = vi.fn()
    const error = new ApiError('Weather service is rate-limiting requests.', {
      code: 'upstream_rate_limited',
      status: 503,
    })
    render(<ErrorState error={error} onRetry={onRetry} />)
    expect(screen.getByRole('alert')).toHaveTextContent('rate-limiting')
    await userEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(onRetry).toHaveBeenCalledOnce()
  })

  it('hides retry for input errors the user must fix', () => {
    const error = new ApiError('Couldn’t find “Atlantis”.', {
      code: 'location_not_found',
      status: 422,
    })
    render(<ErrorState error={error} onRetry={() => {}} />)
    expect(screen.queryByRole('button', { name: 'Retry' })).not.toBeInTheDocument()
  })
})

describe('Notices', () => {
  it('renders the all-unsafe banner as an alert and others as status', () => {
    render(
      <Notices
        allUnsafe
        notices={[
          'No fully safe route — consider delaying departure.',
          'Only 2 distinct routes found for this trip.',
        ]}
      />,
    )
    expect(screen.getByRole('alert')).toHaveTextContent('No fully safe route')
    expect(screen.getByRole('status')).toHaveTextContent('Only 2 distinct routes')
  })

  it('renders nothing without notices', () => {
    const { container } = render(<Notices notices={[]} allUnsafe={false} />)
    expect(container).toBeEmptyDOMElement()
  })
})
