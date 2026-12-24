export const TOKEN_KEY = 'edu_token'
export const ADMIN_TOKEN_KEY = 'admin_token'
export const TEACHER_TOKEN_KEY = 'teacher_token'
export const STUDENT_TOKEN_KEY = 'student_token'

export type TokenScope = 'admin' | 'teacher' | 'student'

const scopeKey = (scope: TokenScope) => {
  if (scope === 'admin') return ADMIN_TOKEN_KEY
  if (scope === 'teacher') return TEACHER_TOKEN_KEY
  return STUDENT_TOKEN_KEY
}

const currentRoute = () => {
  if (typeof window === 'undefined') return ''
  const hash = window.location.hash.replace(/^#/, '')
  return (hash || window.location.pathname).split('?')[0]
}

const scopeFromRoute = (path = currentRoute()): TokenScope => {
  if (path.startsWith('/admin')) return 'admin'
  if (path.startsWith('/teacher')) return 'teacher'
  return 'student'
}

const tokenScope = (token: string): TokenScope | '' => {
  try {
    const raw = (token.split('.')[1] || '').replace(/-/g, '+').replace(/_/g, '/')
    const padded = raw + '==='.slice((raw.length + 3) % 4)
    const json = JSON.parse(atob(padded))
    const loginId = String(json?.loginId ?? '')
    if (loginId.startsWith('T_')) return 'teacher'
    if (loginId.startsWith('S_')) return 'student'
    if (loginId) return 'admin'
  } catch { /* 非 JWT 或解析失败时按作用域隔离处理 */ }
  return ''
}

export const getTokenByScope = (scope: TokenScope) => {
  const scoped = localStorage.getItem(scopeKey(scope))
  if (scoped) return scoped
  const legacy = localStorage.getItem(TOKEN_KEY) || ''
  return tokenScope(legacy) === scope ? legacy : ''
}

export const getToken = () => getTokenByScope(scopeFromRoute())
export const setToken = (token: string, scope = scopeFromRoute()) => {
  if (!token) return
  localStorage.setItem(scopeKey(scope), token)
  localStorage.removeItem(TOKEN_KEY)
}
export const clearToken = (scope = scopeFromRoute()) => {
  localStorage.removeItem(scopeKey(scope))
  localStorage.removeItem(TOKEN_KEY)
}

const prefix = (import.meta.env.VITE_API_PREFIX as string | undefined) || '/dev-api'

type Options = {
  params?: Record<string, string | number | boolean | null | undefined>
  body?: unknown
  headers?: Record<string, string>
  signal?: AbortSignal
  responseType?: 'json' | 'blob'
}

export async function request<T = any>(method: string, path: string, options: Options = {}): Promise<T> {
  let url = `${prefix}${path}`
  if (options.params) {
    const query = new URLSearchParams()
    Object.entries(options.params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') query.append(key, String(value))
    })
    const qs = query.toString()
    if (qs) url += `?${qs}`
  }

  const headers: Record<string, string> = { Accept: 'application/json', ...(options.headers || {}) }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`

  let body: BodyInit | undefined
  if (options.body instanceof FormData) {
    body = options.body
  } else if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(options.body)
  }

  const response = await fetch(url, { method, headers, body, signal: options.signal })
  if (response.status === 401) clearToken()

  if (options.responseType === 'blob') {
    if (!response.ok) throw new Error(`下载失败：HTTP ${response.status}`)
    return await response.blob() as T
  }

  const text = await response.text()
  let data: any = null
  if (text) {
    try { data = JSON.parse(text) } catch { data = text }
  }

  if (!response.ok || (data && typeof data === 'object' && data.code !== undefined && ![0, 200, '0', '200'].includes(data.code))) {
    throw new Error(data?.message || data?.msg || data?.description || `请求失败：HTTP ${response.status}`)
  }
  return (data && typeof data === 'object' && Object.prototype.hasOwnProperty.call(data, 'data') ? data.data : data) as T
}

export const get = <T = any>(path: string, params?: Options['params']) => request<T>('GET', path, { params })
export const post = <T = any>(path: string, body?: unknown) => request<T>('POST', path, { body })
export const put = <T = any>(path: string, body?: unknown) => request<T>('PUT', path, { body })
export const del = <T = any>(path: string) => request<T>('DELETE', path)
export const patch = <T = any>(path: string, body?: unknown) => request<T>('PATCH', path, { body })
export const download = (path: string, params?: Options['params']) => request<Blob>('GET', path, { params, responseType: 'blob' })

export async function getBlob(path: string, params?: Options['params']): Promise<Blob> {
  let url = `${prefix}${path}`
  if (params) {
    const query = new URLSearchParams()
    Object.entries(params).forEach(([key, value]) => {
      if (value !== undefined && value !== null && value !== '') query.append(key, String(value))
    })
    const qs = query.toString()
    if (qs) url += `?${qs}`
  }
  const headers: Record<string, string> = {}
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const response = await fetch(url, { headers })
  if (!response.ok) throw new Error(`下载失败：HTTP ${response.status}`)
  return response.blob()
}

export async function upload<T = any>(path: string, file: File, extra: Record<string, string> = {}) {
  const form = new FormData()
  form.append('file', file)
  Object.entries(extra).forEach(([key, value]) => form.append(key, value))
  return request<T>('POST', path, { body: form })
}
