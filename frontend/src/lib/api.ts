const browserHost = typeof window !== 'undefined' ? window.location.hostname : 'localhost'
const browserProtocol = typeof window !== 'undefined' ? window.location.protocol : 'http:'
const configuredBase = import.meta.env.VITE_API_BASE_URL || `${browserProtocol}//${browserHost}:8000/api`
const API_BASE = configuredBase.replace(/\/+$/, '')
const TOKEN_KEY = 'sports-paradox-token'
const REQUEST_TIMEOUT_MS = 15000
const PUBLIC_CACHE_PREFIX = 'paradox-public-cache-v1:'
const PUBLIC_CACHE_MAX_AGE_MS = 1000 * 60 * 60 * 24 * 3

function readPublicCache<T>(path: string): T | null {
  if (!path.startsWith('/public/')) return null
  try {
    const raw = localStorage.getItem(PUBLIC_CACHE_PREFIX + path)
    if (!raw) return null
    const record = JSON.parse(raw) as { savedAt: number; value: T }
    if (!record || typeof record.savedAt !== 'number' || Date.now() - record.savedAt > PUBLIC_CACHE_MAX_AGE_MS) return null
    return record.value
  } catch { return null }
}
function writePublicCache<T>(path: string, value: T) {
  if (!path.startsWith('/public/')) return
  try { localStorage.setItem(PUBLIC_CACHE_PREFIX + path, JSON.stringify({ savedAt: Date.now(), value })) } catch { /* Storage quota/private mode: network remains authoritative. */ }
}
export function getPublicCacheTimestamp(path: string): number | null {
  if (!path.startsWith('/public/')) return null
  try {
    const raw = localStorage.getItem(PUBLIC_CACHE_PREFIX + path)
    if (!raw) return null
    const record = JSON.parse(raw) as { savedAt?: number }
    return typeof record.savedAt === 'number' ? record.savedAt : null
  } catch { return null }
}

export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (token: string | null) => token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY)

export class ApiError extends Error {
  status: number
  detail: unknown
  constructor(message: string, status: number, detail?: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.detail = detail
  }
}

function notifyDataChange(method: string, path: string) {
  if (typeof window !== 'undefined') window.dispatchEvent(new CustomEvent('sports:data-change', { detail: { method, path, at: Date.now() } }))
}

async function performRequest<T>(path: string, options: RequestInit, attempt: number): Promise<T> {
  const headers = new Headers(options.headers || {})
  if (!(options.body instanceof FormData) && options.body !== undefined) headers.set('Content-Type', 'application/json')
  headers.set('Accept', 'application/json')
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const method = (options.method || 'GET').toUpperCase()
  const controller = new AbortController()
  const timeout = window.setTimeout(() => controller.abort(new DOMException('Request timed out', 'TimeoutError')), REQUEST_TIMEOUT_MS)
  const externalSignal = options.signal
  const abortFromCaller = () => controller.abort(externalSignal?.reason)
  if (externalSignal) {
    if (externalSignal.aborted) abortFromCaller()
    else externalSignal.addEventListener('abort', abortFromCaller, { once: true })
  }
  try {
    const response = await fetch(`${API_BASE}${path.startsWith('/') ? path : `/${path}`}`, { ...options, method, headers, signal: controller.signal, cache: 'no-store' })
    const contentType = response.headers.get('content-type') || ''
    const data = response.status === 204 ? null : contentType.includes('application/json') ? await response.json().catch(() => null) : await response.text().catch(() => '')
    if (!response.ok) {
      const detail = data && typeof data === 'object' ? (data as { detail?: unknown; message?: unknown }).detail ?? (data as { message?: unknown }).message : data
      const message = typeof detail === 'string' ? detail : detail ? JSON.stringify(detail) : `Request failed (${response.status})`
      if (response.status === 401 && token) {
        setToken(null)
        window.dispatchEvent(new CustomEvent('sports:auth-expired'))
      }
      if (method === 'GET' && attempt === 0 && [502, 503, 504].includes(response.status)) {
        await new Promise(resolve => window.setTimeout(resolve, 350))
        return performRequest<T>(path, options, 1)
      }
      throw new ApiError(message, response.status, detail)
    }
    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) notifyDataChange(method, path)
    if (method === 'GET' && path.startsWith('/public/')) writePublicCache(path, data as T)
    return data as T
  } catch (error) {
    if (error instanceof ApiError) throw error
    if (method === 'GET' && path.startsWith('/public/')) {
      const cached = readPublicCache<T>(path)
      if (cached !== null) {
        window.dispatchEvent(new CustomEvent('sports:offline-cache-used', { detail: { path, savedAt: getPublicCacheTimestamp(path) } }))
        return cached
      }
    }
    if (method === 'GET' && attempt === 0 && !externalSignal?.aborted) {
      await new Promise(resolve => window.setTimeout(resolve, 350))
      return performRequest<T>(path, options, 1)
    }
    if (controller.signal.aborted) {
      if (externalSignal?.aborted) throw new ApiError('Request was cancelled.', 0)
      throw new ApiError('The server took too long to respond. Check your connection and try again.', 0)
    }
    throw new ApiError('Unable to reach the server. Check your internet connection and try again.', 0)
  } finally {
    window.clearTimeout(timeout)
    externalSignal?.removeEventListener('abort', abortFromCaller)
  }
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  return performRequest<T>(path, options, 0)
}
export const get = <T,>(path: string) => request<T>(path)
export const post = <T,>(path: string, body?: unknown) => request<T>(path, { method: 'POST', body: body === undefined ? undefined : JSON.stringify(body) })
export const patch = <T,>(path: string, body: unknown) => request<T>(path, { method: 'PATCH', body: JSON.stringify(body) })
export const del = <T,>(path: string) => request<T>(path, { method: 'DELETE' })


let realtimeSource: EventSource | null = null
/** Start the public SSE feed once; domain views refetch their authorised resources on signals. */
export function startRealtimeFeed() {
  if (typeof window === 'undefined' || typeof EventSource === 'undefined' || realtimeSource) return
  realtimeSource = new EventSource(`${API_BASE}/public/stream`)
  realtimeSource.addEventListener('change', (event) => {
    let detail: unknown = undefined
    try { detail = JSON.parse((event as MessageEvent).data) } catch { /* Ignore malformed feed frames. */ }
    window.dispatchEvent(new CustomEvent('sports:server-change', { detail }))
  })
  realtimeSource.onerror = () => {
    // EventSource reconnects automatically and resumes from Last-Event-ID.
    window.dispatchEvent(new CustomEvent('sports:realtime-status', { detail: { connected: false } }))
  }
  realtimeSource.onopen = () => window.dispatchEvent(new CustomEvent('sports:realtime-status', { detail: { connected: true } }))
}

export const postIdempotent = <T,>(path: string, body: unknown, key = crypto.randomUUID()) =>
  request<T>(path, { method: 'POST', headers: { 'Idempotency-Key': key }, body: JSON.stringify(body) })
