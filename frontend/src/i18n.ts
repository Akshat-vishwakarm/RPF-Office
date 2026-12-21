import i18n from 'i18next'
import { initReactI18next } from 'react-i18next'

import enTranslation from './locales/en/translation.json'
import hiTranslation from './locales/hi/translation.json'
import mrTranslation from './locales/mr/translation.json'

export type SupportedLanguage = 'en' | 'hi' | 'mr'

const STORAGE_KEY = 'rpf_language'

export function getSavedLanguage(): SupportedLanguage {
  try {
    const saved = localStorage.getItem(STORAGE_KEY)
    if (saved === 'en' || saved === 'hi' || saved === 'mr') {
      return saved
    }
  } catch {
    // Ignore storage unavailability in restricted environments
  }
  return 'en'
}

export function saveLanguagePreference(lang: SupportedLanguage): void {
  try {
    localStorage.setItem(STORAGE_KEY, lang)
  } catch {
    // Ignore storage unavailability
  }
  document.documentElement.lang = lang
}

i18n.use(initReactI18next).init({
  resources: {
    en: { translation: enTranslation },
    hi: { translation: hiTranslation },
    mr: { translation: mrTranslation },
  },
  lng: getSavedLanguage(),
  fallbackLng: 'en',
  interpolation: {
    escapeValue: false,
  },
})

document.documentElement.lang = i18n.language

export default i18n
