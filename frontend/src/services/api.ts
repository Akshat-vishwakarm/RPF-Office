import type { ConflictIssue } from '../types/api'

const API_BASE = '/api/v1'

let inMemoryCsrfToken: string | null = null

export function setCsrfToken(token: string | null): void {
  inMemoryCsrfToken = token
}

function readCsrfCookie(): string | null {
  if (inMemoryCsrfToken) return inMemoryCsrfToken
  const match = document.cookie.match(/(?:^|;\s*)rpf_csrf=([^;]+)/)
  return match ? decodeURIComponent(match[1]) : null
}

export class ApiError extends Error {
  status: number
  conflicts?: ConflictIssue[]
  warnings?: ConflictIssue[]
  requiresAcknowledgement?: boolean

  constructor(
    message: string,
    status: number,
    extra?: {
      conflicts?: ConflictIssue[]
      warnings?: ConflictIssue[]
      requiresAcknowledgement?: boolean
    },
  ) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.conflicts = extra?.conflicts
    this.warnings = extra?.warnings
    this.requiresAcknowledgement = extra?.requiresAcknowledgement
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit = {},
): Promise<T> {
  const method = (options.method || 'GET').toUpperCase()
  const headers = new Headers(options.headers || {})

  if (!(options.body instanceof FormData) && !headers.has('Content-Type') && method !== 'GET') {
    headers.set('Content-Type', 'application/json')
  }

  if (['POST', 'PUT', 'PATCH', 'DELETE'].includes(method)) {
    const csrf = readCsrfCookie()
    if (csrf) {
      headers.set('X-CSRF-Token', csrf)
    }
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: 'include',
  })

  if (!response.ok) {
    let message = `Request failed (${response.status})`
    let extra: {
      conflicts?: ConflictIssue[]
      warnings?: ConflictIssue[]
      requiresAcknowledgement?: boolean
    } = {}

    try {
      const errBody = await response.json()
      if (typeof errBody.detail === 'string') {
        message = errBody.detail
      } else if (errBody.detail && typeof errBody.detail === 'object') {
        message = errBody.detail.message || message
        extra = {
          conflicts: errBody.detail.conflicts,
          warnings: errBody.detail.warnings,
          requiresAcknowledgement: errBody.detail.requires_acknowledgement,
        }
      }
    } catch {
      // Fall back to status text
    }
    throw new ApiError(message, response.status, extra)
  }

  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export function buildApiUrl(path: string): string {
  return `${API_BASE}${path}`
}
