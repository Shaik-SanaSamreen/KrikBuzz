import { AlertCircle, Lock, LogIn, UserPlus, X } from 'lucide-react'
import { useEffect, useState, type FormEvent } from 'react'
import { AUTH_TOKEN_KEY, AUTH_USER_KEY } from '../../lib/api'
import { extractApiError, submitAuthRequest } from '../../services/matchApi'
import type { AuthUser } from '../../types/cricket'

interface AuthModalProps {
  isOpen: boolean
  initialMode: 'login' | 'signup'
  onClose: () => void
  onAuthSuccess: (user: AuthUser) => void
}

export function AuthModal({ isOpen, initialMode, onClose, onAuthSuccess }: AuthModalProps) {
  const [mode, setMode] = useState<'login' | 'signup'>(initialMode)
  const [name, setName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setMode(initialMode)
    setError(null)
  }, [initialMode, isOpen])

  useEffect(() => {
    if (!isOpen) return
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [isOpen, onClose])

  if (!isOpen) return null

  const handleSubmit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setError(null)
    setSubmitting(true)
    try {
      const response = await submitAuthRequest(mode, {
        email: email.trim(),
        password,
        ...(mode === 'signup' ? { name: name.trim() } : {}),
      })
      localStorage.setItem(AUTH_TOKEN_KEY, response.token)
      localStorage.setItem(AUTH_USER_KEY, JSON.stringify(response.user))
      onAuthSuccess(response.user)
      onClose()
    } catch (err) {
      setError(extractApiError(err, 'Authentication failed. Please check your credentials.'))
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm"
      role="dialog"
      aria-modal="true"
      aria-labelledby="auth-modal-title"
    >
      <div className="relative w-full max-w-md rounded-2xl border border-slate-800 bg-[#0B1120] p-6 shadow-2xl shadow-black/60">
        <button
          type="button"
          onClick={onClose}
          aria-label="Close authentication modal"
          className="absolute top-4 right-4 rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-800/80 hover:text-slate-100 focus-visible:outline-2 focus-visible:outline-emerald-400"
        >
          <X className="h-4 w-4" />
        </button>

        <div className="mb-5 flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl border border-emerald-500/30 bg-emerald-500/10 text-emerald-400">
            {mode === 'login' ? <LogIn className="h-4 w-4" /> : <UserPlus className="h-4 w-4" />}
          </div>
          <div>
            <h2 id="auth-modal-title" className="font-display text-lg font-bold text-white">
              {mode === 'login' ? 'Sign in to Krikbuzz Live' : 'Create your fan account'}
            </h2>
            <p className="text-xs text-slate-400">
              Sync predictions, leaderboard rank, and live fan chat
            </p>
          </div>
        </div>

        <div className="mb-5 grid grid-cols-2 rounded-xl border border-slate-800 bg-slate-950/70 p-1">
          <button
            type="button"
            onClick={() => {
              setMode('login')
              setError(null)
            }}
            className={`rounded-lg py-1.5 text-xs font-semibold transition ${
              mode === 'login'
                ? 'bg-emerald-500/20 text-emerald-300 shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Login
          </button>
          <button
            type="button"
            onClick={() => {
              setMode('signup')
              setError(null)
            }}
            className={`rounded-lg py-1.5 text-xs font-semibold transition ${
              mode === 'signup'
                ? 'bg-emerald-500/20 text-emerald-300 shadow-sm'
                : 'text-slate-400 hover:text-slate-200'
            }`}
          >
            Sign Up
          </button>
        </div>

        {error ? (
          <div
            role="alert"
            className="mb-4 flex items-start gap-2.5 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-xs text-amber-200"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
            <span>{error}</span>
          </div>
        ) : null}

        <form onSubmit={handleSubmit} className="space-y-4">
          {mode === 'signup' ? (
            <div>
              <label htmlFor="auth-username" className="mb-1.5 block text-xs font-medium text-slate-300">
                Display Name
              </label>
              <input
                id="auth-username"
                type="text"
                required
                value={name}
                onChange={(e) => setName(e.target.value)}
                placeholder="e.g. Yorker King"
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 transition focus:border-emerald-500/60 focus:outline-none"
              />
            </div>
          ) : null}

          <div>
            <label htmlFor="auth-email" className="mb-1.5 block text-xs font-medium text-slate-300">
              Email Address
            </label>
            <input
              id="auth-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="fan@krikbuzz.live"
              className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 text-sm text-white placeholder-slate-500 transition focus:border-emerald-500/60 focus:outline-none"
            />
          </div>

          <div>
            <label htmlFor="auth-password" className="mb-1.5 block text-xs font-medium text-slate-300">
              Password
            </label>
            <div className="relative">
              <input
                id="auth-password"
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full rounded-xl border border-slate-800 bg-slate-950/80 px-3.5 py-2.5 pr-9 text-sm text-white placeholder-slate-500 transition focus:border-emerald-500/60 focus:outline-none"
              />
              <Lock className="pointer-events-none absolute top-3 right-3 h-4 w-4 text-slate-500" />
            </div>
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-xl bg-emerald-500 px-4 py-2.5 text-sm font-semibold text-slate-950 transition hover:bg-emerald-400 disabled:cursor-not-allowed disabled:opacity-60"
          >
            {submitting ? 'Connecting...' : mode === 'login' ? 'Sign In' : 'Create Account'}
          </button>
        </form>
      </div>
    </div>
  )
}
