import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { route } from '../test/fixtures'
import { RouteCard } from './RouteCard'

describe('RouteCard', () => {
  it('shows distance, duration and the risk summary', () => {
    render(
      <RouteCard
        route={route(0)}
        index={0}
        recommended={false}
        selected={false}
        onSelect={() => {}}
      />,
    )
    expect(screen.getByText('Fastest')).toBeInTheDocument()
    expect(screen.getByText('294.6 mi · 5h 33m')).toBeInTheDocument()
    expect(screen.getByText('Severe', { selector: 'dt' }).nextSibling).toHaveTextContent('0 mi')
    expect(screen.getByText('High', { selector: 'dt' }).nextSibling).toHaveTextContent('25 mi')
    expect(screen.getByText('1.50')).toBeInTheDocument()
    expect(
      screen.getByRole('img', { name: /Risk along route: Low, Low, High, Low/ }),
    ).toBeInTheDocument()
    expect(screen.queryByText('Recommended')).not.toBeInTheDocument()
  })

  it('shows the Recommended badge and reason', () => {
    render(
      <RouteCard
        route={route(1)}
        index={1}
        recommended
        reason="Fewest severe miles (0)"
        selected
        onSelect={() => {}}
      />,
    )
    expect(screen.getByText('Recommended')).toBeInTheDocument()
    expect(screen.getByText('Fewest severe miles (0)')).toBeInTheDocument()
    expect(screen.getByRole('button')).toHaveAttribute('aria-pressed', 'true')
  })

  it('calls out No Travel miles', () => {
    const r = route(0, {
      summary: { severe_mi: 50, high_mi: 0, no_travel_mi: 25, avg_risk: 3, worst: 'No Travel' },
    })
    render(
      <RouteCard route={r} index={0} recommended={false} selected={false} onSelect={() => {}} />,
    )
    expect(screen.getByText('Includes 25 mi of No Travel conditions')).toBeInTheDocument()
  })

  it('selects on click', async () => {
    const onSelect = vi.fn()
    render(
      <RouteCard
        route={route(0)}
        index={0}
        recommended={false}
        selected={false}
        onSelect={onSelect}
      />,
    )
    await userEvent.click(screen.getByRole('button'))
    expect(onSelect).toHaveBeenCalledOnce()
  })
})
