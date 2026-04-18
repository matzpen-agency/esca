import { createRootRoute, Link, Outlet } from '@tanstack/react-router'
import { TanStackRouterDevtools } from '@tanstack/router-devtools'
import { LayoutDashboard, Database, Key, Activity, Settings, ChevronRight } from 'lucide-react'

export const Route = createRootRoute({
  component: () => (
    <div className="flex min-h-screen bg-abyss-900 text-text-primary">
      {/* Sidebar */}
      <aside className="w-64 bg-abyss-800 border-r border-trench-border flex flex-col">
        <div className="p-6 flex items-center gap-3">
          <div className="w-8 h-8 bg-esca-glow rounded-md glow-esca flex items-center justify-center">
            <Database className="text-abyss-900 w-5 h-5" />
          </div>
          <h1 className="text-xl font-bold tracking-tight">Project Esca</h1>
        </div>

        <nav className="flex-1 px-4 space-y-2 py-4">
          <NavItem to="/" icon={<LayoutDashboard size={18} />} label="Dashboard" />
          <NavItem to="/projects" icon={<Database size={18} />} label="Projects" />
          <NavItem to="/keys" icon={<Key size={18} />} label="API Keys" />
          <NavItem to="/health" icon={<Activity size={18} />} label="System Health" />
        </nav>

        <div className="p-4 border-t border-trench-border">
          <NavItem to="/settings" icon={<Settings size={18} />} label="Settings" />
        </div>
      </aside>

      {/* Main Content */}
      <main className="flex-1 flex flex-col">
        <header className="h-16 border-b border-trench-border bg-abyss-900/80 backdrop-blur-md flex items-center justify-between px-8 sticky top-0 z-10">
          <div className="flex items-center gap-2 text-text-muted text-sm">
            <span>Esca</span>
            <ChevronRight size={14} />
            <span className="text-text-primary">Console</span>
          </div>
          
          <div className="flex items-center gap-4">
            <div className="flex items-center gap-2 px-3 py-1 bg-abyss-800 border border-trench-border rounded-full text-xs">
              <span className="w-2 h-2 bg-bio-cyan rounded-full glow-bio"></span>
              <span>Local Dev</span>
            </div>
            <div className="w-8 h-8 bg-abyss-700 rounded-full border border-trench-border"></div>
          </div>
        </header>

        <div className="p-8">
          <Outlet />
        </div>
      </main>

      <TanStackRouterDevtools />
    </div>
  ),
})

function NavItem({ to, icon, label }: { to: string; icon: React.ReactNode; label: string }) {
  return (
    <Link
      to={to}
      activeProps={{ className: 'bg-bio-cyan/10 text-bio-cyan border-bio-cyan/20' }}
      className="flex items-center gap-3 px-3 py-2 rounded-md hover:bg-abyss-700 transition-all text-text-muted hover:text-text-primary border border-transparent"
    >
      {icon}
      <span className="font-medium text-sm">{label}</span>
    </Link>
  )
}
