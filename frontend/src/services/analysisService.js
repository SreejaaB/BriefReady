// Sends the request to the Flask backend, which calls Gemini (or Groq when
// Gemini fails) and validates the result. There is NO mock fallback: if the live analysis fails, the caller gets
// an ApiError and the UI shows an error. (data/mockAnalysis.js is kept only as
// a fixture for unit tests and as documentation of the response shape.)
import { ApiError, postAnalyze } from './api.js'
import { MAX_REQUEST_CHARS, MIN_REQUEST_CHARS } from '../utils/constants.js'

export function validateRequest(text) {
  const length = text.trim().length
  if (length === 0) return 'Paste a client request to analyse.'
  if (length < MIN_REQUEST_CHARS) return `The request is too short to analyse (minimum ${MIN_REQUEST_CHARS} characters).`
  if (text.length > MAX_REQUEST_CHARS) return `The request is too long. The limit is ${MAX_REQUEST_CHARS.toLocaleString()} characters.`
  return null
}

const ARRAY_FIELDS = ['requirements', 'conflicts', 'completeness', 'questions', 'brief', 'checklist']

// Guard against an unexpected response shape before the UI renders it.
export function isValidAnalysis(data) {
  return Boolean(data) && typeof data === 'object' && ARRAY_FIELDS.every((k) => Array.isArray(data[k]))
}

export async function analyseRequest(text, { signal } = {}) {
  const invalid = validateRequest(text)
  if (invalid) throw new ApiError(invalid, { code: 'invalid_request' })
  const data = await postAnalyze(text, { signal })
  if (!isValidAnalysis(data)) {
    throw new ApiError('The server returned an analysis in an unexpected format. Please try again.', {
      code: 'invalid_response',
      retryable: true,
    })
  }
  return data
}

export const PROVIDER_NAMES = { gemini: 'Google Gemini', groq: 'Groq' }

export function providerName(id) {
  return PROVIDER_NAMES[id] || 'The AI service'
}

// Short, user-facing explanation for each error code. Falls back to the
// server's own (already safe) message.
export function describeError(error) {
  const name = providerName(error?.provider)
  switch (error?.code) {
    case 'network_error':
      return 'We could not reach the BriefReady service. Check your internet connection, then try again.'
    case 'all_providers_failed':
      return `Both AI services (Google Gemini and Groq) failed${error.attempts ? ` after ${error.attempts} attempts in total` : ''}. ${
        error.retryAfterSeconds ? `You can try again in ${error.retryAfterSeconds} seconds.` : 'Please try again in a minute.'
      }`
    case 'client_timeout':
      return 'The analysis took too long. The AI services may be busy. Please try again in a moment.'
    case 'timeout':
      return `The analysis took too long. ${name} may be busy. Please try again in a moment.`
    case 'upstream_unavailable':
      return `${name} is busy or unavailable right now${error.attempts ? ` (tried ${error.attempts} times)` : ''}. Please try again in a minute.`
    case 'rate_limited':
      return error.retryAfterSeconds
        ? `The ${name} usage limit was reached. You can try again in ${error.retryAfterSeconds} seconds.`
        : `The ${name} usage limit was reached. Please wait a minute and try again.`
    case 'malformed_response':
    case 'invalid_response':
      return 'The AI returned an incomplete answer. Please try again.'
    default:
      return error?.message || 'Something went wrong. Please try again.'
  }
}

// Short heading for the error panel, chosen by error type.
export function errorTitle(code) {
  switch (code) {
    case 'network_error':
      return 'Can’t reach BriefReady'
    case 'rate_limited':
      return 'Usage limit reached'
    case 'all_providers_failed':
    case 'upstream_unavailable':
      return 'The AI service is busy'
    case 'timeout':
    case 'client_timeout':
      return 'The analysis took too long'
    case 'invalid_request':
    case 'request_too_long':
      return 'Please check your request'
    default:
      return 'The request could not be analysed'
  }
}

// Developer-only hint shown inside "Technical details".
export function technicalHint(code) {
  if (code === 'network_error') return 'The browser could not connect to the backend API. Check that the Flask backend is running.'
  return null
}
