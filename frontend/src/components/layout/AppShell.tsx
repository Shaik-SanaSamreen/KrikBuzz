import { useEffect, useState, type ReactNode } from 'react'
import { AUTH_TOKEN_KEY, AUTH_USER_KEY } from '../../lib/api'
import { checkHealth } from '../../services/matchApi'
import type { AuthUser } from '../../types/cricket'
import { AuthModal } from './AuthModal'
import { Header } from './Header'

interface AppShellProps {
  children: ReactNode
}

function readStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(AUTH_USER_KEY)
    const token = localStorage.getItem(AUTH_TOKEN_KEY)
    if (!raw || !token) return null
    return JSON.parse(raw) as AuthUser
  } catch {
    return null
  }
}

export function AppShell({ children }: AppShellProps) {
  const [backendOnline, setBackendOnline] = useState<boolean | null>(null)
  const [currentUser, setCurrentUser] = useState<AuthUser | null>(() => readStoredUser())
  const [authModalOpen, setAuthModalOpen] = useState(false)
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('login')

  useEffect(() => {
    let active = true
    checkHealth()
      .then((res) => {
        if (active) setBackendOnline(res.status === 'ok')
      })
      .catch(() => {
        if (active) setBackendOnline(false)
      })
    return () => {
      active = false
    }
  }, [])

  const handleOpenAuth = (mode: 'login' | 'signup') => {
    setAuthMode(mode)
    setAuthModalOpen(true)
  }

  const handleLogout = () => {
    localStorage.removeItem(AUTH_TOKEN_KEY)
    localStorage.removeItem(AUTH_USER_KEY)
    setCurrentUser(null)
  }

  return (
    <div className="flex min-h-screen flex-col">
      <Header
        backendOnline={backendOnline}
        currentUser={currentUser}
        onOpenAuth={handleOpenAuth}
        onLogout={handleLogout}
      />
      <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 sm:px-6 lg:px-8">
        {children}
      </main>
      <footer className="border-t border-slate-800/70 bg-[#050811]/80">
        <div className="mx-auto flex max-w-[1440px] flex-col items-center justify-between gap-2 px-4 py-4 text-xs text-slate-500 sm:flex-row sm:px-6 lg:px-8">
          <span>Krikbuzz Live — Broadcast Match Centre</span>
          <span>Live data, predictions, and AI match insights</span>
        </div>
      </footer>
      <AuthModal
        isOpen={authModalOpen}
        initialMode={authMode}
        onClose={() => setAuthModalOpen(false)}
        onAuthSuccess={(user) => setCurrentUser(user)}
      />
    </div>
  )
}
