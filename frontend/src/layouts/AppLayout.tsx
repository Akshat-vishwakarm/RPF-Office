import { useState, type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import { useTranslation } from 'react-i18next'
import {
  BarChart3,
  Briefcase,
  CalendarClock,
  ClipboardList,
  Clock,
  FileUp,
  History,
  LayoutDashboard,
  LogOut,
  MapPin,
  Menu,
  PanelLeftClose,
  PanelLeftOpen,
  Settings,
  Shield,
  UserCog,
  Users,
  X,
} from 'lucide-react'

import { useAuth } from '../hooks/useAuth'
import { LanguageSwitcher } from '../components/LanguageSwitcher'

interface NavItem {
  to: string
  labelKey: string
  icon: typeof LayoutDashboard
  permission?: string
}

const NAV_ITEMS: NavItem[] = [
  { to: '/', labelKey: 'nav.dashboard', icon: LayoutDashboard, permission: 'dashboard:view' },
  { to: '/staff', labelKey: 'nav.staff', icon: Users, permission: 'staff:view' },
  { to: '/rosters', labelKey: 'nav.rosters', icon: ClipboardList, permission: 'rosters:view' },
  { to: '/locations', labelKey: 'nav.locations', icon: MapPin, permission: 'locations:view' },
  { to: '/shifts', labelKey: 'nav.shifts', icon: Clock, permission: 'shifts:view' },
  { to: '/leave', labelKey: 'nav.leave', icon: CalendarClock, permission: 'leave:view' },
  { to: '/outstation', labelKey: 'nav.outstation', icon: Briefcase, permission: 'outstation:view' },
  { to: '/imports', labelKey: 'nav.imports', icon: FileUp, permission: 'imports:view' },
  { to: '/reports', labelKey: 'nav.reports', icon: BarChart3, permission: 'reports:view' },
  { to: '/users', labelKey: 'nav.users', icon: UserCog, permission: 'users:manage' },
  { to: '/audit', labelKey: 'nav.audit', icon: History, permission: 'audit:view' },
  { to: '/settings', labelKey: 'nav.settings', icon: Settings },
]

export function AppLayout({ children }: { children: ReactNode }) {
  const { t } = useTranslation()
  const { user, activePostId, setActivePostId, hasPermission, logout } = useAuth()
  const navigate = useNavigate()
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)

  const visibleNav = NAV_ITEMS.filter(
    (item) => !item.permission || hasPermission(item.permission),
  )

  const handleLogout = async () => {
    await logout()
    navigate('/login')
  }

  const sidebarContent = (
    <div className="flex h-full flex-col bg-[#0F2942] text-slate-100">
      <div className="flex items-center justify-between border-b border-white/10 px-4 py-3.5">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-blue-600/30 border border-blue-400/30">
            <Shield className="h-4 w-4 text-blue-200" />
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold tracking-wide text-white">
                {t('app.name')}
              </div>
              <div className="truncate text-[11px] text-blue-200/80">
                {t('app.demoBadge')}
              </div>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          className="hidden rounded p-1 text-blue-200 hover:bg-white/10 lg:block cursor-pointer"
          aria-label="Toggle sidebar"
        >
          {collapsed ? <PanelLeftOpen className="h-4 w-4" /> : <PanelLeftClose className="h-4 w-4" />}
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          className="rounded p-1 text-blue-200 hover:bg-white/10 lg:hidden"
          aria-label="Close navigation"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-3">
        {visibleNav.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === '/'}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-blue-600/30 text-white border border-blue-400/30'
                    : 'text-slate-200/85 hover:bg-white/10 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{t(item.labelKey)}</span>}
            </NavLink>
          )
        })}
      </nav>

      <div className="border-t border-white/10 p-3">
        {!collapsed && user && (
          <div className="mb-2.5 rounded-md bg-white/5 px-2.5 py-2">
            <div className="truncate text-xs font-semibold text-white">{user.full_name}</div>
            <div className="truncate text-[11px] uppercase tracking-wider text-blue-200">
              {user.roles.join(', ')}
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={() => void handleLogout()}
          className="flex w-full items-center gap-2.5 rounded-md px-3 py-2 text-sm font-medium text-red-200 hover:bg-red-500/20 cursor-pointer"
        >
          <LogOut className="h-4 w-4 shrink-0" />
          {!collapsed && <span>{t('nav.logout')}</span>}
        </button>
      </div>
    </div>
  )

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside
        className={`no-print hidden shrink-0 transition-all duration-200 lg:block ${
          collapsed ? 'w-16' : 'w-64'
        }`}
      >
        <div className="sticky top-0 h-screen">{sidebarContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="no-print fixed inset-0 z-50 flex lg:hidden">
          <div className="w-64 shrink-0">{sidebarContent}</div>
          <div
            className="flex-1 bg-slate-900/50"
            onClick={() => setMobileOpen(false)}
          />
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="no-print sticky top-0 z-30 flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-4 py-2.5 lg:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="rounded-md border border-slate-200 p-1.5 text-slate-700 hover:bg-slate-100 lg:hidden"
              aria-label="Open navigation"
            >
              <Menu className="h-5 w-5" />
            </button>

            {user && user.posts.length > 0 && (
              <div className="flex items-center gap-2">
                <label htmlFor="header-post-select" className="hidden text-xs font-medium text-slate-500 sm:inline">
                  {t('app.selectPost')}:
                </label>
                <select
                  id="header-post-select"
                  value={activePostId || ''}
                  onChange={(e) => setActivePostId(e.target.value || null)}
                  className="rounded-md border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-medium text-slate-800 focus:border-[#0F2942] focus:outline-none"
                >
                  {user.can_access_all_posts && <option value="">{t('app.allPosts')}</option>}
                  {user.posts.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.code} — {p.name}
                    </option>
                  ))}
                </select>
              </div>
            )}
          </div>

          <div className="flex items-center gap-3">
            <LanguageSwitcher />
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  )
}
