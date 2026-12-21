import { Globe } from 'lucide-react'
import { useTranslation } from 'react-i18next'

import { useAuth } from '../hooks/useAuth'
import type { SupportedLanguage } from '../i18n'

const LANGUAGES: Array<{ code: SupportedLanguage; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'mr', label: 'मराठी' },
]

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const { i18n } = useTranslation()
  const { changeLanguage } = useAuth()
  const current = (i18n.language || 'en').slice(0, 2) as SupportedLanguage

  return (
    <div className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 p-0.5">
      {!compact && <Globe className="ml-1.5 h-3.5 w-3.5 text-slate-500" />}
      {LANGUAGES.map((lang) => {
        const active = current === lang.code
        return (
          <button
            key={lang.code}
            type="button"
            onClick={() => void changeLanguage(lang.code)}
            data-testid={`lang-btn-${lang.code}`}
            className={`rounded px-2 py-1 text-xs font-medium transition-colors cursor-pointer ${
              active
                ? 'bg-[#0F2942] text-white shadow-xs'
                : 'text-slate-700 hover:bg-slate-200/70'
            }`}
          >
            {lang.label}
          </button>
        )
      })}
    </div>
  )
}
