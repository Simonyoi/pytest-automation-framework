import axios, {
  type AxiosRequestConfig,
  type InternalAxiosRequestConfig,
} from 'axios'
import { MSG } from '../constants/messages'
import { useAuthStore } from '../stores/auth'
import type { ApiResponse, AuthData } from '../types'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) || '/api/v1'

interface RetryableConfig extends InternalAxiosRequestConfig {
  _retry?: boolean
}

export const api = axios.create({
  baseURL: API_BASE,
  timeout: 20000,
})

function isAuthEntryUrl(url: string): boolean {
  return (
    url.includes('/auth/login') ||
    url.includes('/auth/register') ||
    url.includes('/auth/refresh')
  )
}

function redirectToLogin(): void {
  const { pathname, search } = window.location
  if (pathname === '/login' || pathname === '/register') {
    return
  }
  const redirect = encodeURIComponent(`${pathname}${search}`)
  window.location.assign(`/login?redirect=${redirect}`)
}

function clearAndRedirect(): void {
  useAuthStore.getState().clearAuth()
  redirectToLogin()
}

let refreshPromise: Promise<string> | null = null

async function requestRefresh(): Promise<string> {
  const refreshToken = useAuthStore.getState().refreshToken
  if (!refreshToken) {
    throw new Error('missing refresh token')
  }
  const response = await axios.post<ApiResponse<AuthData>>(
    `${API_BASE}/auth/refresh`,
    { refresh_token: refreshToken },
    { timeout: 20000 },
  )
  const data = response.data.data
  useAuthStore.getState().updateSession(data.access_token, data.refresh_token, data.user)
  return data.access_token
}

function getRefreshedToken(): Promise<string> {
  if (!refreshPromise) {
    refreshPromise = requestRefresh().finally(() => {
      refreshPromise = null
    })
  }
  return refreshPromise
}

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

/** Raised when the server answers 2xx but the envelope says `code != 0`. */
export class ApiContractError extends Error {
  readonly code: number

  constructor(code: number, text: string) {
    super(text)
    this.name = 'ApiContractError'
    this.code = code
  }
}

api.interceptors.response.use(
  (response) => {
    const body = response.data as ApiResponse<unknown> | undefined
    if (body && typeof body === 'object' && typeof body.code === 'number' && body.code !== 0) {
      // A 200 carrying a business error must never be treated as success.
      return Promise.reject(
        new ApiContractError(body.code, body.message || MSG.OPERATION_FAILED),
      )
    }
    return response
  },
  async (error) => {
    const original = error.config as RetryableConfig | undefined
    const status = error.response?.status
    const url = original?.url ?? ''
    const backendMessage = (error.response?.data as { message?: unknown } | undefined)?.message

    // A disabled account is not recoverable by refreshing the token.
    if (
      status === 403 &&
      typeof backendMessage === 'string' &&
      backendMessage.includes(MSG.DISABLED)
    ) {
      clearAndRedirect()
      return Promise.reject(error)
    }

    if (status === 401 && original && !original._retry && !isAuthEntryUrl(url)) {
      original._retry = true
      try {
        const accessToken = await getRefreshedToken()
        original.headers.Authorization = `Bearer ${accessToken}`
        return api(original)
      } catch {
        clearAndRedirect()
        return Promise.reject(error)
      }
    }
    return Promise.reject(error)
  },
)

function unwrap<T>(response: { data: ApiResponse<T> }): T {
  return response.data.data
}

export async function apiGet<T>(
  url: string,
  config?: AxiosRequestConfig,
): Promise<T> {
  return unwrap(await api.get<ApiResponse<T>>(url, config))
}

export function newIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID()
  }
  return `idem-${Date.now()}-${Math.random().toString(16).slice(2)}`
}

export async function apiPost<T>(
  url: string,
  body?: unknown,
  options: { idempotent?: boolean; config?: AxiosRequestConfig } = {},
): Promise<T> {
  const headers: Record<string, string> = {}
  if (options.idempotent) {
    headers['Idempotency-Key'] = newIdempotencyKey()
  }
  const response = await api.post<ApiResponse<T>>(url, body, {
    ...options.config,
    headers: { ...headers, ...(options.config?.headers as Record<string, string> | undefined) },
  })
  return unwrap(response)
}

export async function apiPatch<T>(
  url: string,
  body?: unknown,
  config?: AxiosRequestConfig,
): Promise<T> {
  return unwrap(await api.patch<ApiResponse<T>>(url, body, config))
}

export async function apiDelete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
  return unwrap(await api.delete<ApiResponse<T>>(url, config))
}

export async function apiUpload<T>(
  url: string,
  formData: FormData,
  config?: AxiosRequestConfig,
): Promise<T> {
  return unwrap(await api.post<ApiResponse<T>>(url, formData, config))
}

export function getErrorMessage(error: unknown, fallback: string): string {
  if (axios.isAxiosError(error)) {
    const backendMessage = error.response?.data?.message
    if (typeof backendMessage === 'string' && backendMessage.trim()) {
      return backendMessage
    }
    if (!error.response) {
      return MSG.NETWORK_ERROR
    }
  }
  if (error instanceof Error && error.message) {
    return error.message
  }
  return fallback
}
