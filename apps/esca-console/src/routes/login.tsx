import { createFileRoute, Outlet, useLocation } from '@tanstack/react-router'
import { LayoutDashboard, Loader2 } from 'lucide-react'
import { DeepOceanBackground } from '../components/DeepOceanBackground'
import { EscaCursor } from '../components/EscaCursor'
import { useAuthConfig } from '../api/queries'

export const Route = createFileRoute('/login')({
  component: Login,
})

function Login() {
  const { pathname } = useLocation()
  const { data: authConfig, isLoading } = useAuthConfig()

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
          {isLoading ? (
            <div className="flex flex-col items-center justify-center py-8 space-y-4">
              <Loader2 className="w-8 h-8 animate-spin text-bio-cyan" />
              <p className="text-sm text-text-muted">Loading authentication methods...</p>
            </div>
          ) : authConfig?.methods && authConfig.methods.length > 0 ? (
            authConfig.methods.map((method) => (
              <button
                key={method.id}
                onClick={() => handleLogin(method.id)}
                className={`w-full flex items-center justify-center gap-3 px-6 py-3 rounded-md font-bold transition-all shadow-lg active:scale-95 ${
                  method.id === 'google' 
                    ? 'bg-white text-black hover:bg-gray-100' 
                    : 'bg-bio-cyan text-abyss-900 hover:scale-105 glow-bio'
                }`}
              >
                {method.icon.startsWith('http') ? (
                  <img src={method.icon} className="w-5 h-5" alt={method.name} />
                ) : (
                  <LayoutDashboard size={20} />
                )}
                Sign in with {method.name}
              </button>
            ))
          ) : (
            <div className="p-4 bg-red-500/10 border border-red-500/20 rounded-md text-red-400 text-sm">
              No authentication methods are currently enabled. Please contact your administrator.
            </div>
          )}
        </div>

        <p className="text-xs text-text-muted/60">
          By continuing, you agree to the deep-sea navigation terms.
        </p>
      </div>
    </div>
  )
}
