import { LogOut, Menu, Radio, Trophy, Tv, Home as HomeIcon, Zap, X } from 'lucide-react'
import { useState } from 'react'
import { NavLink } from 'react-router-dom'
import type { AuthUser } from '../../types/cricket'

interface HeaderProps {
  backendOnline: boolean | null
  currentUser: AuthUser | null
  onOpenAuth: (mode: 'login' | 'signup') => void
  onLogout: () => void
}

const NAV_ITEMS = [
  { label: 'Home', to: '/', icon: HomeIcon },
  { label: 'Live Matches', to: '/matches', icon: Tv },
  { label: 'Predictions', to: '/predictions', icon: Zap },
  { label: 'Leaderboard', to: '/leaderboard', icon: Trophy },
] as const

export function Header({ backendOnline, currentUser, onOpenAuth, onLogout }: HeaderProps) {
  const [mobileOpen, setMobileOpen] = useState(false)

  return (
    <header className="sticky top-0 z-40 border-b border-slate-800/80 bg-[#060913]/90 backdrop-blur-xl">
      <div className="mx-auto flex h-16 max-w-[1440px] items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
        {/* Brand */}
        <NavLink
          to="/"
          className="group flex items-center gap-3 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-emerald-400"
        >
          <div className="relative flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/40 bg-gradient-to-br from-emerald-500/20 to-slate-900 shadow-inner shadow-emerald-500/10">
            <Radio className="h-4.5 w-4.5 text-emerald-400 transition-transform duration-300 group-hover:scale-110" />
            <span className="absolute -top-1 -right-1 flex h-2.5 w-2.5">
              <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-emerald-400 opacity-75" />
              <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-emerald-500" />
            </span>
          </div>
          <div className="flex flex-col">
            <div className="flex items-center gap-2">
              <span className="font-display text-base font-extrabold tracking-tight text-white sm:text-lg">
                KRIKBUZZ
              </span>
              <span className="rounded-md border border-amber-400/30 bg-amber-400/10 px-1.5 py-0.5 font-mono text-[10px] font-bold tracking-wider text-amber-300 uppercase">
                LIVE
              </span>
            </div>
            <span className="hidden text-[11px] font-medium text-slate-400 sm:block">
              Real-Time Match Centre &amp; AI
            </span>
          </div>
        </NavLink>

        {/* Desktop Navigation */}
        <nav aria-label="Primary navigation" className="hidden items-center gap-1 md:flex">
          {NAV_ITEMS.map(({ label, to, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              end={to === '/'}
              className={({ isActive }) =>
                `inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                  isActive
                    ? 'border border-emerald-500/30 bg-emerald-500/12 text-emerald-300'
                    : 'border border-transparent text-slate-300 hover:bg-slate-800/60 hover:text-white'
                }`
              }
            >
              <Icon className="h-4 w-4" />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>

        {/* Right Actions */}
        <div className="flex items-center gap-2.5">
          {/* Honest API health indicator */}
          <div
            className="hidden items-center gap-1.5 rounded-full border border-slate-800 bg-slate-900/80 px-2.5 py-1 text-[11px] font-medium text-slate-300 xl:flex"
            title="Backend API status"
          >
            <span
              className={`h-2 w-2 rounded-full ${
                backendOnline === true
                  ? 'bg-emerald-400 shadow-[0_0_8px_rgba(52,211,153,0.75)]'
                  : backendOnline === false
                    ? 'bg-rose-400'
                    : 'bg-slate-500'
              }`}
            />
            <span>
              {backendOnline === true
                ? 'API Online'
                : backendOnline === false
                  ? 'API Offline'
                  : 'Checking API'}
            </span>
          </div>

          {currentUser ? (
            <div className="hidden items-center gap-2 sm:flex">
              <div className="flex items-center gap-2 rounded-lg border border-slate-800 bg-slate-900/80 px-3 py-1.5 text-xs">
                <span className="font-semibold text-white">{currentUser.name}</span>
                <span className="rounded bg-emerald-500/15 px-1.5 py-0.5 font-mono text-[10px] font-semibold text-emerald-300 uppercase">
                  {currentUser.role}
                </span>
              </div>
              <button
                type="button"
                onClick={onLogout}
                aria-label="Sign out"
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700/80 bg-slate-900/70 px-3 py-1.5 text-xs font-semibold text-slate-300 transition hover:border-slate-600 hover:text-white"
              >
                <LogOut className="h-3.5 w-3.5" />
                <span>Logout</span>
              </button>
            </div>
          ) : (
            <div className="hidden items-center gap-2 sm:flex">
              <button
                type="button"
                onClick={() => onOpenAuth('login')}
                className="rounded-lg border border-slate-700/80 bg-slate-900/70 px-3.5 py-1.5 text-xs font-semibold text-slate-200 transition hover:border-slate-600 hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-emerald-400"
              >
                Login
              </button>
              <button
                type="button"
                onClick={() => onOpenAuth('signup')}
                className="rounded-lg bg-emerald-500 px-3.5 py-1.5 text-xs font-semibold text-slate-950 shadow-sm shadow-emerald-500/20 transition hover:bg-emerald-400 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-emerald-400"
              >
                Sign Up
              </button>
            </div>
          )}

          {/* Mobile Menu Toggle */}
          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-expanded={mobileOpen}
            aria-controls="mobile-nav-drawer"
            aria-label={mobileOpen ? 'Close navigation menu' : 'Open navigation menu'}
            className="inline-flex items-center justify-center rounded-lg border border-slate-800 bg-slate-900/80 p-2 text-slate-300 transition hover:bg-slate-800 hover:text-white md:hidden"
          >
            {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Navigation Drawer */}
      {mobileOpen ? (
        <div
          id="mobile-nav-drawer"
          className="border-t border-slate-800/80 bg-[#080D1A] px-4 py-4 md:hidden"
        >
          <nav aria-label="Mobile navigation" className="space-y-1">
            {NAV_ITEMS.map(({ label, to, icon: Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                onClick={() => setMobileOpen(false)}
                className={({ isActive }) =>
                  `flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition ${
                    isActive
                      ? 'border border-emerald-500/30 bg-emerald-500/12 text-emerald-300'
                      : 'text-slate-300 hover:bg-slate-800/60 hover:text-white'
                  }`
                }
              >
                <Icon className="h-4 w-4" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>

          {currentUser ? (
            <div className="mt-4 flex items-center justify-between border-t border-slate-800/80 pt-4 sm:hidden">
              <span className="text-xs font-semibold text-white">
                {currentUser.name} ({currentUser.role})
              </span>
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false)
                  onLogout()
                }}
                className="rounded-xl border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs font-semibold text-slate-200"
              >
                Logout
              </button>
            </div>
          ) : (
            <div className="mt-4 grid grid-cols-2 gap-2.5 border-t border-slate-800/80 pt-4 sm:hidden">
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false)
                  onOpenAuth('login')
                }}
                className="rounded-xl border border-slate-700 bg-slate-900 py-2 text-xs font-semibold text-slate-200"
              >
                Login
              </button>
              <button
                type="button"
                onClick={() => {
                  setMobileOpen(false)
                  onOpenAuth('signup')
                }}
                className="rounded-xl bg-emerald-500 py-2 text-xs font-semibold text-slate-950"
              >
                Sign Up
              </button>
            </div>
          )}
        </div>
      ) : null}
    </header>
  )
}
