import { createRootRouteWithContext, Link, Outlet, useLocation, redirect } from '@tanstack/react-router'
import { TanStackRouterDevtools } from '@tanstack/router-devtools'
import { LayoutDashboard, Database, Key, Activity, ChevronRight, HardDrive, LogOut, User as UserIcon } from 'lucide-react'
import { EscaCursor } from '../components/EscaCursor'
import { DeepOceanBackground } from '../components/DeepOceanBackground'
import { useAuth } from '../hooks/useAuth'

interface MyRouterContext {
  auth: ReturnType<typeof useAuth>
}

export const Route = createRootRouteWithContext<MyRouterContext>()({
  beforeLoad: ({ location }) => {
    const isPublicRoute = ['/', '/login', '/login/callback'].includes(location.pathname)
    const token = localStorage.getItem('esca_token')
    if (!token && !isPublicRoute) {
      throw redirect({ to: '/login' })
    }
  },
  component: RootComponent,
  errorComponent: ErrorPage,
  notFoundComponent: NotFoundPage,
})

function RootComponent() {
  const { user, logout, isLoading } = useAuth()
  const location = useLocation()

  const isPublicRoute = ['/', '/login', '/login/callback'].includes(location.pathname)

  if (isLoading) {
    return (
      <div className="min-h-screen bg-abyss-900 flex items-center justify-center">
        <div className="w-12 h-12 border-4 border-bio-cyan border-t-transparent rounded-full animate-spin"></div>
      </div>
    )
  }

  if (isPublicRoute) {
    return (
      <>
        <Outlet />
        <TanStackRouterDevtools />
      </>
    )
  }

  return (
    <div className="flex min-h-screen bg-transparent text-text-primary relative overflow-hidden">
      <DeepOceanBackground />
      <EscaCursor />
      
      {/* Sidebar */}
      <aside className="w-64 bg-abyss-800/40 backdrop-blur-xl border-r border-trench-border flex flex-col z-20">
        <div className="p-6 flex items-center gap-3">
          <div className="w-10 h-10 flex items-center justify-center overflow-hidden rounded-lg">
            <img src="/logo.png" alt="Esca Logo" className="w-full h-full object-contain" />
          </div>
          <h1 className="text-xl font-bold tracking-tight bg-gradient-to-r from-esca-glow to-bio-cyan bg-clip-text text-transparent">
            Esca
          </h1>
        </div>

        <nav className="flex-1 px-4 space-y-2 py-4">
          <NavItem to="/dashboard" icon={<LayoutDashboard size={18} />} label="Dashboard" />
          <NavItem to="/projects" icon={<Database size={18} />} label="Projects" />
          <NavItem to="/keys" icon={<Key size={18} />} label="API Keys" />
          <NavItem to="/pointers" icon={<HardDrive size={18} />} label="Data Pointers" />
          {user?.is_admin && <NavItem to="/admin" icon={<Activity size={18} />} label="Administration" />}
        </nav>

        <div className="p-4 border-t border-trench-border">
          <button 
            onClick={() => logout()}
            className="w-full flex items-center gap-3 px-3 py-2 rounded-md hover:bg-red-500/10 text-text-muted hover:text-red-400 transition-all text-sm font-medium"
          >
            <LogOut size={18} />
            Sign Out
          </button>
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col z-10">
        <header className="h-16 border-b border-trench-border bg-abyss-900/40 backdrop-blur-md flex items-center justify-between px-8 sticky top-0 z-10">
          <div className="flex items-center gap-2 text-text-muted text-sm">
            <span>Esca</span>
            <ChevronRight size={14} />
            <span className="text-text-primary">Console</span>
          </div>
          
          <div className="flex items-center gap-4">
            <div className="flex flex-col items-end mr-2">
              <span className="text-xs font-bold text-text-primary">{user?.full_name || user?.email}</span>
              <span className="text-[10px] text-text-muted uppercase tracking-widest">{user?.is_admin ? 'Administrator' : 'User'}</span>
            </div>
            <div className="w-10 h-10 bg-abyss-800 rounded-full border border-trench-border flex items-center justify-center overflow-hidden">
               {user?.is_admin ? <UserIcon size={20} className="text-esca-glow" /> : <UserIcon size={20} className="text-bio-cyan" />}
            </div>
          </div>
        </header>

        <div className="p-8">
          <Outlet />
        </div>
      </main>

      <TanStackRouterDevtools />
    </div>
  )
}

function ErrorPage({ error }: { error: any }) {
  return (
    <div className="flex min-h-screen bg-abyss-900 text-text-primary relative overflow-hidden items-center justify-center p-4">
      <DeepOceanBackground />
      <EscaCursor />
      
      <div className="z-20 text-center space-y-6 max-w-lg p-12 bg-abyss-800/40 backdrop-blur-xl border border-esca-glow/20 rounded-2xl shadow-2xl animate-in zoom-in duration-500">
        <div className="w-20 h-20 bg-esca-glow/10 rounded-full flex items-center justify-center mx-auto border border-esca-glow/30">
          <Activity size={40} className="text-esca-glow animate-pulse" />
        </div>
        
        <div className="space-y-2">
          <h1 className="text-4xl font-bold tracking-tight">Pressure Alert</h1>
          <p className="text-text-muted">The system encountered an unexpected depth error.</p>
        </div>
        
        <div className="bg-abyss-900/50 p-4 rounded-lg border border-trench-border text-left">
          <p className="text-xs font-mono text-esca-glow break-all">
            {error?.message || 'Unknown system failure'}
          </p>
        </div>
        
        <div className="pt-4">
          <Link
            to="/"
            className="inline-flex items-center gap-2 bg-bio-cyan text-abyss-900 px-6 py-3 rounded-full font-bold hover:scale-105 transition-all glow-bio"
          >
            <LayoutDashboard size={18} />
            Resurface to Dashboard
          </Link>
        </div>
      </div>
    </div>
  )
}

function NotFoundPage() {
  return (
    <div className="flex min-h-screen bg-abyss-900 text-text-primary relative overflow-hidden items-center justify-center p-4">
      <DeepOceanBackground />
      <EscaCursor />
      
      <div className="z-20 text-center space-y-6 max-w-md p-12 bg-abyss-800/40 backdrop-blur-xl border border-bio-cyan/20 rounded-2xl shadow-2xl animate-in fade-in duration-500">
        <div className="w-20 h-20 bg-bio-cyan/10 rounded-full flex items-center justify-center mx-auto border border-bio-cyan/30">
          <Database size={40} className="text-bio-cyan" />
        </div>
        
        <div className="space-y-2">
          <h1 className="text-5xl font-bold tracking-tighter">404</h1>
          <p className="text-text-muted text-lg font-medium">Lost in the Abyss</p>
          <p className="text-text-muted/60 text-sm">The coordinates you specified do not exist in our deep sea mapping.</p>
        </div>
        
        <div className="pt-4">
          <Link
            to="/"
            className="inline-flex items-center gap-2 bg-bio-cyan text-abyss-900 px-8 py-3 rounded-full font-bold hover:scale-105 transition-all glow-bio"
          >
            <LayoutDashboard size={18} />
            Back to Base
          </Link>
        </div>
      </div>
    </div>
  )
}

function NavItem({ to, icon, label }: { to: string; icon: React.ReactNode; label: string }) {
  return (
    <Link
      to={to}
      activeProps={{ className: 'bg-bio-cyan/10 text-bio-cyan border-bio-cyan/20' }}
      className="flex items-center gap-3 px-3 py-2 rounded-md hover:bg-abyss-700/50 transition-all text-text-muted hover:text-text-primary border border-transparent"
    >
      {icon}
      <span className="font-medium text-sm">{label}</span>
    </Link>
  )
}
