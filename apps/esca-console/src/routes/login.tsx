import { createFileRoute, Outlet, useLocation } from '@tanstack/react-router'
import { LayoutDashboard } from 'lucide-react'
import { DeepOceanBackground } from '../components/DeepOceanBackground'
import { EscaCursor } from '../components/EscaCursor'

export const Route = createFileRoute('/login')({
  component: Login,
})

function Login() {
  const { pathname } = useLocation()
  const handleLogin = (provider: string) => {
    window.location.href = `/api/login/${provider}`
  }

  if (pathname !== '/login') {
    return <Outlet />
  }

  return (
    <div className="flex min-h-screen bg-abyss-900 text-text-primary relative overflow-hidden items-center justify-center p-4">
      <DeepOceanBackground />
      <EscaCursor />

      <div className="z-20 text-center space-y-8 max-w-md w-full p-12 bg-abyss-800/40 backdrop-blur-xl border border-bio-cyan/20 rounded-2xl shadow-2xl animate-in zoom-in duration-500">
        <div className="space-y-2">
          <div className="w-20 h-20 bg-abyss-800 rounded-full flex items-center justify-center mx-auto border border-bio-cyan/30 mb-4 overflow-hidden shadow-2xl glow-bio">
            <img src="/logo.png" alt="Esca Logo" className="w-full h-full object-cover" />
          </div>
          <h1 className="text-3xl font-bold tracking-tight">Access Console</h1>
          <p className="text-text-muted">Enter the deep context management system.</p>
        </div>

        <div className="space-y-4">
          <button
            onClick={() => handleLogin('google')}
            className="w-full flex items-center justify-center gap-3 bg-white text-black px-6 py-3 rounded-md font-bold hover:bg-gray-100 transition-all shadow-lg active:scale-95"
          >
            <img src="https://www.google.com/favicon.ico" className="w-5 h-5" alt="Google" />
            Sign in with Google
          </button>

          <button
            onClick={() => handleLogin('keycloak')}
            className="w-full flex items-center justify-center gap-3 bg-bio-cyan text-abyss-900 px-6 py-3 rounded-md font-bold hover:scale-105 transition-all glow-bio active:scale-95"
          >
            <LayoutDashboard size={20} />
            Sign in with Keycloak
          </button>
        </div>

        <p className="text-xs text-text-muted/60">
          By continuing, you agree to the deep-sea navigation terms.
        </p>
      </div>
    </div>
  )
}
