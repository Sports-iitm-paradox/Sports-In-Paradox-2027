const browserHost = typeof window !== 'undefined' ? window.location.hostname : 'localhost'
const browserProtocol = typeof window !== 'undefined' ? window.location.protocol : 'http:'
// When testing from a phone over the same Wi-Fi, use the host computer's LAN IP
// rather than localhost (which would point back to the phone itself).
const API_BASE = import.meta.env.VITE_API_BASE_URL || `${browserProtocol}//${browserHost}:8000/api`
const TOKEN_KEY = 'sports-paradox-token'
export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (token: string | null) => token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY)

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers || {})
  if (!(options.body instanceof FormData) && options.body) headers.set('Content-Type', 'application/json')
  const token = getToken()
  if (token) headers.set('Authorization', `Bearer ${token}`)
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers })
  const data = response.status === 204 ? null : await response.json().catch(() => null)
  if (!response.ok) {
    const message = data?.detail || data?.message || `Request failed (${response.status})`
    if (response.status === 401 && token) setToken(null)
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message))
  }
  return data as T
}
export const get = <T,>(path:string) => request<T>(path)
export const post = <T,>(path:string, body?:unknown) => request<T>(path,{method:'POST',body: body === undefined ? undefined : JSON.stringify(body)})
export const patch = <T,>(path:string, body:unknown) => request<T>(path,{method:'PATCH',body:JSON.stringify(body)})
export const del = <T,>(path:string) => request<T>(path,{method:'DELETE'})
