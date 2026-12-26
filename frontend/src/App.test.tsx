import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { fireEvent, render, screen, within } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import App from './App'
import { heatmap, plan } from './test/fixtures'

// Leaflet needs a real canvas/layout; the map has its own e2e coverage.
vi.mock('./components/map/RouteMap', () => ({
  default: (props: { plan?: { routes: unknown[] }; hourIndex: number }) => (
    <div data-testid="map">{`${props.plan?.routes.length ?? 0} routes @ ${props.hourIndex}h`}</div>
  ),
}))

type Handler = (url: string, init?: RequestInit) => Response

function mockApi(handler: Handler) {
  return vi
    .spyOn(globalThis, 'fetch')
    .mockImplementation(async (input, init) => handler(String(input), init))
}

const json = (status: number, body: unknown) => new Response(JSON.stringify(body), { status })

function renderApp() {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  render(
    <QueryClientProvider client={client}>
      <App />
    </QueryClientProvider>,
  )
  return userEvent.setup()
}

const calls = (spy: ReturnType<typeof mockApi>, path: string) =>
  spy.mock.calls.filter(([url]) => String(url).startsWith(path)).length

describe('App', () => {
  it('shows the empty state first', async () => {
    mockApi(() => json(200, { status: 'ok' }))
    renderApp()
    expect(screen.getByText('Compare up to three routes')).toBeInTheDocument()
    expect(await screen.findByTestId('map')).toHaveTextContent('0 routes')
  })

  it('plans a trip, recommends a route and fetches the heatmap exactly once', async () => {
    const api = mockApi((url) => {
      if (url.startsWith('/api/plan'))
        return json(200, plan({ notices: ['Only 2 distinct routes found for this trip.'] }))
      if (url.startsWith('/api/heatmap')) return json(200, heatmap())
      return json(200, { status: 'ok' })
    })
    const user = renderApp()
    await user.click(screen.getByRole('button', { name: 'Plan route' }))

    const recommended = (await screen.findByText('Recommended')).closest('button')!
    expect(within(recommended).getByText('Alternative')).toBeInTheDocument()
    expect(recommended).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByText(/Fewest severe miles \(0\)/)).toBeInTheDocument()
    expect(screen.getByText('Only 2 distinct routes found for this trip.')).toBeInTheDocument()

    const body = JSON.parse(
      String(api.mock.calls.find(([u]) => String(u) === '/api/plan')![1]!.body),
    )
    expect(body).toMatchObject({ origin: 'Chicago, IL', load_lb: 45000, spacing_mi: 25 })

    const slider = await screen.findByRole('slider', { name: 'Hours after departure' })
    await screen.findByText('+0h')
    expect(calls(api, '/api/heatmap')).toBe(1)
    expect(api.mock.calls.find(([u]) => String(u).startsWith('/api/heatmap'))![0]).toContain(
      'load_lb=45000',
    )

    // Spec acceptance: dragging the slider makes zero network calls.
    const before = api.mock.calls.length
    for (const hour of [6, 12, 24, 48, 3])
      fireEvent.change(slider, { target: { value: String(hour) } })
    expect(api.mock.calls.length).toBe(before)
    expect(screen.getByTestId('map')).toHaveTextContent('2 routes @ 3h')
  })

  it('lets the user pick another route', async () => {
    mockApi((url) =>
      url.startsWith('/api/plan')
        ? json(200, plan())
        : json(200, url.includes('heatmap') ? heatmap() : {}),
    )
    const user = renderApp()
    await user.click(screen.getByRole('button', { name: 'Plan route' }))
    const fastest = (await screen.findByText('Fastest')).closest('button')!
    await user.click(fastest)
    expect(fastest).toHaveAttribute('aria-pressed', 'true')
  })

  it('shows the all-unsafe banner', async () => {
    mockApi((url) =>
      url.startsWith('/api/plan')
        ? json(
            200,
            plan({
              all_routes_unsafe: true,
              notices: ['No fully safe route — consider delaying departure.'],
            }),
          )
        : json(200, url.includes('heatmap') ? heatmap() : {}),
    )
    const user = renderApp()
    await user.click(screen.getByRole('button', { name: 'Plan route' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('No fully safe route')
  })

  it('shows an API error with a retry that re-sends the same request', async () => {
    let attempts = 0
    mockApi((url) => {
      if (!url.startsWith('/api/plan')) return json(200, url.includes('heatmap') ? heatmap() : {})
      attempts += 1
      return attempts === 1
        ? json(503, {
            error: {
              code: 'upstream_rate_limited',
              message: 'The weather service is rate-limiting requests. Please retry in about 30 s.',
              retry_after_s: 30,
            },
          })
        : json(200, plan())
    })
    const user = renderApp()
    await user.click(screen.getByRole('button', { name: 'Plan route' }))
    expect(await screen.findByText(/rate-limiting requests/)).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByText('Recommended')).toBeInTheDocument()
    expect(attempts).toBe(2)
  })

  it('puts location errors under the right input', async () => {
    mockApi((url) =>
      url.startsWith('/api/plan')
        ? json(422, {
            error: {
              code: 'location_not_found',
              message: 'Couldn’t find “Atlantis”.',
              field: 'destination',
            },
          })
        : json(200, {}),
    )
    const user = renderApp()
    await user.click(screen.getByRole('button', { name: 'Plan route' }))
    await screen.findAllByText('Couldn’t find “Atlantis”.')
    expect(screen.getByLabelText('Destination')).toHaveAttribute('aria-invalid', 'true')
  })
})
