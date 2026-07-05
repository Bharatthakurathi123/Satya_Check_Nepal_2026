// Lightweight JSON API helper with bearer-token auth.
// The token is kept in localStorage so it survives reloads.

const TOKEN_KEY = 'satyacheck_token'

export function getToken() {
  return localStorage.getItem(TOKEN_KEY)
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export function authHeaders() {
  const token = getToken()
  return token ? { Authorization: `Bearer ${token}` } : {}
}

export async function apiFetch(path, { method = 'GET', body, auth = true } = {}) {
  const headers = {
    ...(body !== undefined ? { 'Content-Type': 'application/json' } : {}),
    ...(auth ? authHeaders() : {}),
  }

  const response = await fetch(path, {
    method,
    headers,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  })

  let data = null
  try {
    data = await response.json()
  } catch {
    // No JSON body (e.g. empty response); keep data as null.
  }

  if (!response.ok) {
    let detail = data?.detail
    if (Array.isArray(detail)) detail = 'Invalid request.'
    const error = new Error(detail || `Request failed (${response.status})`)
    error.status = response.status
    throw error
  }

  return data
}
