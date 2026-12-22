import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { persistLocalLanguage } from '../i18n';
import { api } from '../services/api';
import type { UserProfile } from '../types/api';

interface AuthContextValue {
  user: UserProfile | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  switchLanguage: (lang: 'en' | 'hi' | 'mr') => Promise<void>;
  hasPermission: (perm: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const { i18n } = useTranslation();

  useEffect(() => {
    let active = true;
    api
      .getSession()
      .then((res) => {
        if (!active) return;
        if (!res.authenticated || !res.user) {
          setUser(null);
          return;
        }
        setUser(res.user);
        const lang = res.user.preferred_language || 'en';
        if (i18n.language !== lang) {
          i18n.changeLanguage(lang);
          persistLocalLanguage(lang);
        }
      })
      .catch(() => {
        if (active) setUser(null);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [i18n]);

  const login = useCallback(
    async (username: string, password: string) => {
      const res = await api.login(username, password);
      setUser(res.user);
      const lang = res.user.preferred_language || 'en';
      await i18n.changeLanguage(lang);
      persistLocalLanguage(lang);
    },
    [i18n],
  );

  const logout = useCallback(async () => {
    try {
      await api.logout();
    } finally {
      setUser(null);
    }
  }, []);

  const switchLanguage = useCallback(
    async (lang: 'en' | 'hi' | 'mr') => {
      await i18n.changeLanguage(lang);
      persistLocalLanguage(lang);
      if (user) {
        try {
          const updated = await api.updateLanguage(lang);
          setUser(updated);
        } catch {
          // Keep local language change even if transient network error
        }
      }
    },
    [i18n, user],
  );

  const hasPermission = useCallback(
    (perm: string) => Boolean(user?.permissions.includes(perm)),
    [user],
  );

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, switchLanguage, hasPermission }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within AuthProvider');
  }
  return ctx;
}
