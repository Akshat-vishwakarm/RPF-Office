import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import i18n, { saveLanguagePreference, type SupportedLanguage } from '../i18n'
import { apiRequest, setCsrfToken } from '../services/api'
import type { AuthUser, UserPreference } from '../types/api'

interface AuthContextValue {
  user: AuthUser | null
  isLoading: boolean
  activePostId: string | null
  setActivePostId: (postId: string | null) => void
  login: (username: string, password: string) => Promise<AuthUser>
  logout: () => Promise<void>
  refreshUser: () => Promise<void>
  changeLanguage: (lang: SupportedLanguage) => Promise<void>
  hasPermission: (perm: string) => boolean
  hasAnyPermission: (perms: string[]) => boolean
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null)
  const [isLoading, setIsLoading] = useState(true)
  const [activePostId, setActivePostId] = useState<string | null>(null)

  const applyUserSession = useCallback(
    (u: AuthUser | null) => {
      setUser(u)
      setCsrfToken(u?.csrf_token ?? null)
      if (u) {
        const prefLang = u.preference?.language
        if (prefLang === 'en' || prefLang === 'hi' || prefLang === 'mr') {
          if (i18n.language !== prefLang) {
            void i18n.changeLanguage(prefLang)
          }
          saveLanguagePreference(prefLang)
        }
        const defaultPost =
          u.preference?.default_post_id ||
          u.primary_post_id ||
          (u.posts.length > 0 ? u.posts[0].id : null)
        setActivePostId((prev) => prev || defaultPost)
      } else {
        setActivePostId(null)
      }
    },
    [],
  )

  const refreshUser = useCallback(async () => {
    try {
      const me = await apiRequest<AuthUser>('/auth/me')
      applyUserSession(me)
    } catch {
      applyUserSession(null)
    } finally {
      setIsLoading(false)
    }
  }, [applyUserSession])

  useEffect(() => {
    void refreshUser()
  }, [refreshUser])

  const login = useCallback(
    async (username: string, password: string): Promise<AuthUser> => {
      const loggedIn = await apiRequest<AuthUser>('/auth/login', {
        method: 'POST',
        body: JSON.stringify({ username, password }),
      })
      applyUserSession(loggedIn)
      return loggedIn
    },
    [applyUserSession],
  )

  const logout = useCallback(async () => {
    try {
      await apiRequest('/auth/logout', { method: 'POST' })
    } finally {
      applyUserSession(null)
    }
  }, [applyUserSession])

  const changeLanguage = useCallback(
    async (lang: SupportedLanguage) => {
      await i18n.changeLanguage(lang)
      saveLanguagePreference(lang)
      if (user) {
        try {
          const updatedPref = await apiRequest<UserPreference>('/auth/preferences', {
            method: 'PUT',
            body: JSON.stringify({ language: lang }),
          })
          setUser((prev) => (prev ? { ...prev, preference: updatedPref } : prev))
        } catch {
          // Local switch stays immediate even if network update fails temporarily
        }
      }
    },
    [user],
  )

  const hasPermission = useCallback(
    (perm: string) => {
      if (!user) return false
      return user.permissions.includes(perm)
    },
    [user],
  )

  const hasAnyPermission = useCallback(
    (perms: string[]) => {
      if (!user) return false
      return perms.some((p) => user.permissions.includes(p))
    },
    [user],
  )

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      activePostId,
      setActivePostId,
      login,
      logout,
      refreshUser,
      changeLanguage,
      hasPermission,
      hasAnyPermission,
    }),
    [
      user,
      isLoading,
      activePostId,
      login,
      logout,
      refreshUser,
      changeLanguage,
      hasPermission,
      hasAnyPermission,
    ],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
