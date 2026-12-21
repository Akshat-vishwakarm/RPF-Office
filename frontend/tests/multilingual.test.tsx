import { describe, expect, it } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'

import en from '../src/locales/en/translation.json'
import hi from '../src/locales/hi/translation.json'
import mr from '../src/locales/mr/translation.json'
import i18n from '../src/i18n'
import { AuthProvider } from '../src/hooks/useAuth'
import { ToastProvider } from '../src/hooks/useToast'
import { LoginPage } from '../src/pages/LoginPage'
import { SearchableStaffSelect } from '../src/components/SearchableStaffSelect'
import type { StaffAvailabilityItem } from '../src/types/api'

function flattenKeys(obj: Record<string, unknown>, prefix = ''): string[] {
  const keys: string[] = []
  for (const [k, v] of Object.entries(obj)) {
    const next = prefix ? `${prefix}.${k}` : k
    if (v && typeof v === 'object' && !Array.isArray(v)) {
      keys.push(...flattenKeys(v as Record<string, unknown>, next))
    } else {
      keys.push(next)
    }
  }
  return keys.sort()
}

describe('Multilingual Translation Parity & Switching', () => {
  it('has identical translation keys across English, Hindi, and Marathi', () => {
    const enKeys = flattenKeys(en)
    const hiKeys = flattenKeys(hi)
    const mrKeys = flattenKeys(mr)
    expect(hiKeys).toEqual(enKeys)
    expect(mrKeys).toEqual(enKeys)
  })

  it('switches English -> Hindi -> Marathi without reload on LoginPage', async () => {
    await i18n.changeLanguage('en')
    const qc = new QueryClient()
    render(
      <QueryClientProvider client={qc}>
        <ToastProvider>
          <AuthProvider>
            <MemoryRouter>
              <LoginPage />
            </MemoryRouter>
          </AuthProvider>
        </ToastProvider>
      </QueryClientProvider>,
    )

    expect(await screen.findByRole('heading', { name: 'RPF Duty Manager' })).toBeInTheDocument()

    fireEvent.click(screen.getByTestId('lang-btn-hi'))
    expect(await screen.findByRole('heading', { name: 'आरपीएफ ड्यूटी प्रबंधक' })).toBeInTheDocument()

    fireEvent.click(screen.getByTestId('lang-btn-mr'))
    expect(await screen.findByRole('heading', { name: 'आरपीएफ कर्तव्य व्यवस्थापक' })).toBeInTheDocument()

    await i18n.changeLanguage('en')
  })

  it('filters searchable manual staff dropdown by name, rank, or employee ID', () => {
    const staff: StaffAvailabilityItem[] = [
      {
        id: '1',
        employee_code: 'DEMO-BUD-001',
        full_name: 'Vikram Kulkarni',
        rank_code: 'IPF',
        status: 'active',
        availability_status: 'available',
        availability_detail: null,
      },
      {
        id: '2',
        employee_code: 'DEMO-BUD-006',
        full_name: 'Kiran Pawar',
        rank_code: 'HC',
        status: 'active',
        availability_status: 'leave',
        availability_detail: 'CL',
      },
    ]

    let picked = ''
    render(
      <SearchableStaffSelect
        staffList={staff}
        value=""
        onChange={(id) => {
          picked = id
        }}
      />,
    )

    fireEvent.click(screen.getByRole('button'))
    const searchInput = screen.getByPlaceholderText(/Search staff/i)
    fireEvent.change(searchInput, { target: { value: 'Kiran' } })

    expect(screen.queryByText(/Vikram Kulkarni/i)).not.toBeInTheDocument()
    const itemBtn = screen.getByText(/Kiran Pawar/i)
    fireEvent.click(itemBtn)
    expect(picked).toBe('2')
  })
})
