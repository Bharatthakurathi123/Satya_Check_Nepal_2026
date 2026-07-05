import { authHeaders } from './api'

// POST a JSON body to a Server-Sent Events endpoint and yield each parsed event.
//
// The backend streams progress as `data: {json}\n\n` frames (see backend/api/sse.py)
// and terminates the run with a `done` event (carrying the full result) or an
// `error` event. EventSource only supports GET, so we read the response body
// stream manually to keep using POST with a JSON payload. The auth header (when a
// user is logged in) attributes the scan to that user for their history.
export async function* streamEvents(url, body, { signal } = {}) {
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify(body),
    signal,
  })

  // Request validation (e.g. claim length) is rejected before the stream starts
  // and comes back as a normal JSON error response.
  if (!response.ok) {
    let detail
    try {
      detail = (await response.json()).detail
    } catch {
      detail = null
    }
    if (Array.isArray(detail)) detail = 'Invalid request.'
    throw new Error(detail || `Request failed (${response.status})`)
  }

  if (!response.body) {
    throw new Error('Streaming is not supported in this browser.')
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''

  try {
    for (;;) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })

      let separator
      while ((separator = buffer.indexOf('\n\n')) !== -1) {
        const frame = buffer.slice(0, separator)
        buffer = buffer.slice(separator + 2)

        const data = frame
          .split('\n')
          .filter((line) => line.startsWith('data:'))
          .map((line) => line.slice(5).replace(/^ /, ''))
          .join('\n')

        if (!data) continue
        try {
          yield JSON.parse(data)
        } catch {
          // Skip malformed frames rather than aborting the whole stream.
        }
      }
    }
  } finally {
    reader.cancel().catch(() => {})
  }
}
