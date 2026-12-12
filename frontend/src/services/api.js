// Central place for all calls to the BriefReady Flask backend.
// In local development VITE_API_BASE_URL is empty and Vite proxies /api.
// In production set VITE_API_BASE_URL to the deployed backend URL.
const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')

// The backend gives up after ANALYSIS_DEADLINE_SECONDS (50s by default, Gemini
// plus the Groq fallback), so the browser waits a little longer than that.
export const CLIENT_TIMEOUT_MS = 70_000

export class ApiError extends Error {
  constructor(message, { status = 0, code = 'unknown_error', retryable = false, retryAfterSeconds = null, upstream = null, attempts = null, provider = null, providers = null } = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.retryable = retryable
    this.retryAfterSeconds = retryAfterSeconds
    this.upstream = upstream
    this.attempts = attempts
    this.provider = provider // which AI service failed: 'gemini' or 'groq'
    this.providers = providers // when both failed: one entry per provider
  }
}

async function request(path, { timeoutMs = 15_000, signal, ...options } = {}) {
  const controller = new AbortController()
  let timedOut = false
  const timer = setTimeout(() => {
    timedOut = true
    controller.abort()
  }, timeoutMs)
  const onAbort = () => controller.abort()
  signal?.addEventListener('abort', onAbort)

  let response
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      ...options,
      headers: { 'Content-Type': 'application/json', ...options.headers },
      signal: controller.signal,
    })
  } catch {
    if (signal?.aborted) throw new DOMException('Cancelled', 'AbortError')
    if (timedOut) {
      throw new ApiError('The analysis is taking longer than expected. Please try again.', { code: 'client_timeout', retryable: true })
    }
    throw new ApiError('Cannot reach the BriefReady server. Check that the backend is running and try again.', {
      code: 'network_error',
      retryable: true,
    })
  } finally {
    clearTimeout(timer)
    signal?.removeEventListener('abort', onAbort)
  }

  const data = await response.json().catch(() => null)
  if (!response.ok) {
    throw new ApiError(data?.error || `The server returned an error (HTTP ${response.status}).`, {
      status: response.status,
      code: data?.code || 'http_error',
      retryable: Boolean(data?.retryable) || response.status >= 500,
      retryAfterSeconds: data?.retryAfterSeconds ?? (Number(response.headers.get('Retry-After')) || null),
      upstream: data?.upstream ?? null,
      attempts: data?.attempts ?? null,
      provider: data?.provider ?? null,
      providers: Array.isArray(data?.providers) ? data.providers : null,
    })
  }
  if (data === null) {
    throw new ApiError('The server sent a response that could not be read.', { status: response.status, code: 'invalid_response', retryable: true })
  }
  return data
}

export function getHealth() {
  return request('/api/health')
}

export function postAnalyze(text, { signal } = {}) {
  return request('/api/analyze', {
    method: 'POST',
    body: JSON.stringify({ request: text }),
    timeoutMs: CLIENT_TIMEOUT_MS,
    signal,
  })
}

// Applies the client's answers to clarification questions (see backend/app/routes/clarify.py).
// Takes about as long as an analysis when new answers are checked by the AI; a rebuild
// without new answers (removing one) needs no AI call and is quick.
export function postClarify(body, { signal } = {}) {
  return request('/api/clarify', {
    method: 'POST',
    body: JSON.stringify(body),
    timeoutMs: CLIENT_TIMEOUT_MS,
    signal,
  })
}
