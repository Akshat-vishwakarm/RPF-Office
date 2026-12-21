import '@testing-library/jest-dom/vitest'
import { vi } from 'vitest'
import '../src/i18n'

// Default fetch stub for isolated component unit tests
if (!globalThis.fetch) {
  globalThis.fetch = vi.fn()
}
vi.stubGlobal(
  'fetch',
  vi.fn().mockResolvedValue(
    new Response(JSON.stringify({ detail: 'Authentication required' }), {
      status: 401,
      headers: { 'Content-Type': 'application/json' },
    }),
  ),
)
