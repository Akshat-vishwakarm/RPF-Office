import React from 'react';
import { Link, useLocation } from 'react-router-dom';
import { useTranslation } from 'react-i18next';
import { FileSpreadsheet, History, LogOut, ShieldCheck } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { LanguageSwitcher } from '../components/LanguageSwitcher';

export function DeskLayout({ children }: { children: React.ReactNode }) {
  const { t } = useTranslation();
  const { user, logout, hasPermission } = useAuth();
  const location = useLocation();

  const canSeeAdmin =
    hasPermission('posts.manage') || hasPermission('users.manage') || hasPermission('audit.view');

  const navItems = [
    { to: '/', label: t('nav.dailySheets'), icon: FileSpreadsheet, show: true },
    { to: '/past', label: t('nav.pastSheets'), icon: History, show: true },
    { to: '/admin', label: t('nav.admin'), icon: ShieldCheck, show: canSeeAdmin },
  ].filter((item) => item.show);

  return (
    <div className="min-h-screen flex flex-col bg-slate-100 text-slate-900">
      <header className="no-print bg-[#123B66] text-white border-b-2 border-[#0B1F36] shadow-xs">
        <div className="max-w-[1600px] mx-auto px-3 sm:px-5 py-2 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-4">
            <Link to="/" className="flex flex-col leading-tight">
              <span className="text-base font-bold tracking-wide">{t('app.title')}</span>
              <span className="text-[11px] text-slate-200">{t('app.subtitle')}</span>
            </Link>

            <nav className="flex items-center gap-1 sm:gap-2">
              {navItems.map((item) => {
                const Icon = item.icon;
                const active =
                  item.to === '/'
                    ? location.pathname === '/' || location.pathname.startsWith('/sheets/')
                    : location.pathname.startsWith(item.to);
                return (
                  <Link
                    key={item.to}
                    to={item.to}
                    className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded text-xs sm:text-sm font-medium transition-colors ${
                      active
                        ? 'bg-white text-[#123B66] font-semibold'
                        : 'text-slate-100 hover:bg-[#1b4e84]'
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </Link>
                );
              })}
            </nav>
          </div>

          <div className="flex items-center gap-2 sm:gap-3">
            <LanguageSwitcher />
            {user && (
              <div className="hidden md:flex flex-col items-end text-right leading-tight text-xs border-l border-slate-400/40 pl-3">
                <span className="font-semibold text-white">{user.full_name}</span>
                <span className="text-[11px] text-slate-200">
                  {user.roles.map((r) => r.name).join(', ')}
                </span>
              </div>
            )}
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded bg-slate-900/50 hover:bg-red-700 text-white text-xs font-medium transition-colors cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span>{t('app.logout')}</span>
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-[1600px] w-full mx-auto px-2 sm:px-4 py-3">{children}</main>
    </div>
  );
}
