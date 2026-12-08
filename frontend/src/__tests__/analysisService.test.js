import { afterEach, describe, expect, it, vi } from 'vitest'
import { analyseRequest, describeError, isValidAnalysis, validateRequest } from '../services/analysisService.js'
import { ApiError } from '../services/api.js'
import { MOCK_ANALYSIS } from '../data/mockAnalysis.js'
import { SAMPLE_REQUEST } from '../data/sampleRequest.js'

const LIVE = { ...structuredClone(MOCK_ANALYSIS), source: 'ai', model: 'gemini-3.5-flash-lite', attempts: 1 }

function mockFetch(impl) {
  const fn = vi.fn(impl)
  vi.stubGlobal('fetch', fn)
  return fn
}

function jsonResponse(status, body, headers = {}) {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json', ...headers } })
}

afterEach(() => vi.unstubAllGlobals())

describe('validateRequest', () => {
  it('rejects empty, short and too-long input', () => {
    expect(validateRequest('   ')).toMatch(/Paste/)
    expect(validateRequest('too short')).toMatch(/too short/)
    expect(validateRequest('x'.repeat(5001))).toMatch(/too long/)
    expect(validateRequest(SAMPLE_REQUEST)).toBeNull()
  })
})

describe('analyseRequest (live endpoint)', () => {
  it('POSTs the request text as JSON to /api/analyze and returns the analysis', async () => {
    const fetch = mockFetch(async () => jsonResponse(200, LIVE))
    const result = await analyseRequest(SAMPLE_REQUEST)
    expect(result.source).toBe('ai')
    const [url, options] = fetch.mock.calls[0]
    expect(url).toBe('/api/analyze')
    expect(options.method).toBe('POST')
    expect(JSON.parse(options.body)).toEqual({ request: SAMPLE_REQUEST })
  })

  it('does not call the server for invalid input', async () => {
    const fetch = mockFetch(async () => jsonResponse(200, LIVE))
    await expect(analyseRequest('hi')).rejects.toMatchObject({ code: 'invalid_request' })
    expect(fetch).not.toHaveBeenCalled()
  })

  it('turns a server error into an ApiError with upstream details and never returns mock data', async () => {
    mockFetch(async () =>
      jsonResponse(503, { error: 'busy', code: 'upstream_unavailable', retryable: true, attempts: 3, upstream: { http: 503, status: 'UNAVAILABLE' } }),
    )
    const err = await analyseRequest(SAMPLE_REQUEST).catch((e) => e)
    expect(err).toBeInstanceOf(ApiError)
    expect(err).toMatchObject({ status: 503, code: 'upstream_unavailable', retryable: true, attempts: 3 })
    expect(err.upstream).toEqual({ http: 503, status: 'UNAVAILABLE' })
    expect(describeError(err)).toMatch(/tried 3 times/)
  })

  it('reports when both Gemini and Groq failed, with each provider\'s details', async () => {
    const providers = [
      { provider: 'gemini', model: 'gemini-3.5-flash-lite', code: 'upstream_unavailable', upstream: { http: 503, status: 'UNAVAILABLE' }, attempts: 3 },
      { provider: 'groq', model: 'openai/gpt-oss-120b', code: 'timeout', upstream: { http: null, status: 'APITimeoutError' }, attempts: 1 },
    ]
    mockFetch(async () => jsonResponse(503, { error: 'both failed', code: 'all_providers_failed', retryable: true, attempts: 4, providers }))
    const err = await analyseRequest(SAMPLE_REQUEST).catch((e) => e)
    expect(err.code).toBe('all_providers_failed')
    expect(err.providers).toEqual(providers)
    expect(describeError(err)).toMatch(/Both AI services \(Google Gemini and Groq\) failed after 4 attempts/)
  })

  it('names the provider that failed', async () => {
    mockFetch(async () => jsonResponse(429, { error: 'limit', code: 'rate_limited', retryable: true, provider: 'groq' }))
    const err = await analyseRequest(SAMPLE_REQUEST).catch((e) => e)
    expect(err.provider).toBe('groq')
    expect(describeError(err)).toMatch(/Groq usage limit/)
  })

  it('reports rate limits with the wait time', async () => {
    mockFetch(async () => jsonResponse(429, { error: 'limit', code: 'rate_limited', retryable: true, retryAfterSeconds: 40 }))
    const err = await analyseRequest(SAMPLE_REQUEST).catch((e) => e)
    expect(err.retryAfterSeconds).toBe(40)
    expect(describeError(err)).toMatch(/40 seconds/)
  })

  it('reports a network failure when the backend is down', async () => {
    mockFetch(async () => {
      throw new TypeError('Failed to fetch')
    })
    const err = await analyseRequest(SAMPLE_REQUEST).catch((e) => e)
    expect(err.code).toBe('network_error')
    expect(err.retryable).toBe(true)
  })

  it('rejects a 200 response with the wrong shape', async () => {
    mockFetch(async () => jsonResponse(200, { hello: 'world' }))
    await expect(analyseRequest(SAMPLE_REQUEST)).rejects.toMatchObject({ code: 'invalid_response' })
  })

  it('can be cancelled', async () => {
    mockFetch((_url, { signal }) => new Promise((_resolve, reject) => signal.addEventListener('abort', () => reject(new DOMException('x', 'AbortError')))))
    const controller = new AbortController()
    const pending = analyseRequest(SAMPLE_REQUEST, { signal: controller.signal })
    controller.abort()
    await expect(pending).rejects.toMatchObject({ name: 'AbortError' })
  })
})

describe('isValidAnalysis', () => {
  it('accepts the documented shape', () => {
    expect(isValidAnalysis(LIVE)).toBe(true)
    expect(isValidAnalysis({ requirements: [] })).toBe(false)
    expect(isValidAnalysis(null)).toBe(false)
  })
})
