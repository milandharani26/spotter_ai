import { ApiError, request } from './client'

function respond(status: number, body: unknown) {
  return vi
    .spyOn(globalThis, 'fetch')
    .mockResolvedValue(
      new Response(typeof body === 'string' ? body : JSON.stringify(body), { status }),
    )
}

describe('request', () => {
  it('returns parsed JSON on success', async () => {
    respond(200, { status: 'ok' })
    await expect(request('/api/health')).resolves.toEqual({ status: 'ok' })
  })

  it('turns the error envelope into an ApiError', async () => {
    respond(400, {
      error: {
        code: 'validation_error',
        message: 'Load too big',
        fields: { load_lb: ['Load too big'] },
      },
    })
    const error = await request('/api/plan').catch((e: unknown) => e)
    expect(error).toBeInstanceOf(ApiError)
    expect(error).toMatchObject({
      code: 'validation_error',
      status: 400,
      message: 'Load too big',
      fields: { load_lb: 'Load too big' },
      isTransient: false,
    })
  })

  it('keeps retry hints for rate limits', async () => {
    respond(503, {
      error: { code: 'upstream_rate_limited', message: 'Retry in about 30 s.', retry_after_s: 30 },
    })
    await expect(request('/api/plan')).rejects.toMatchObject({
      retryAfterS: 30,
      isTransient: true,
    })
  })

  it('reports network failures clearly', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new TypeError('Failed to fetch'))
    await expect(request('/api/plan')).rejects.toMatchObject({
      code: 'network_error',
      status: 0,
      isTransient: true,
    })
  })

  it('handles non-JSON error bodies', async () => {
    respond(502, '<html>Bad gateway</html>')
    await expect(request('/api/plan')).rejects.toMatchObject({
      code: 'unexpected_response',
      message: 'Unexpected server response (HTTP 502).',
    })
  })

  it('lets aborts propagate untouched', async () => {
    vi.spyOn(globalThis, 'fetch').mockRejectedValue(new DOMException('aborted', 'AbortError'))
    await expect(request('/api/plan')).rejects.toBeInstanceOf(DOMException)
  })
})
