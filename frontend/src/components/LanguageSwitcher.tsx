import { useTranslation } from 'react-i18next';
import { useAuth } from '../hooks/useAuth';

const LANGUAGES: Array<{ code: 'en' | 'hi' | 'mr'; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'mr', label: 'मराठी' },
];

export function LanguageSwitcher({ compact = false }: { compact?: boolean }) {
  const { i18n } = useTranslation();
  const { switchLanguage } = useAuth();
  const current = (i18n.language || 'en').slice(0, 2);

  return (
    <div
      className="inline-flex items-center rounded border border-slate-500/60 bg-slate-900/40 p-0.5 text-xs"
      role="group"
      aria-label="Language switcher"
    >
      {LANGUAGES.map((lang) => {
        const active = current === lang.code;
        return (
          <button
            key={lang.code}
            type="button"
            onClick={() => void switchLanguage(lang.code)}
            data-testid={`lang-${lang.code}`}
            className={`px-2 py-1 rounded-sm font-medium transition-colors cursor-pointer ${
              active
                ? 'bg-white text-slate-900 shadow-xs'
                : compact
                  ? 'text-slate-200 hover:bg-slate-700/70'
                  : 'text-slate-100 hover:bg-slate-700/70'
            }`}
          >
            {lang.label}
          </button>
        );
      })}
    </div>
  );
}
