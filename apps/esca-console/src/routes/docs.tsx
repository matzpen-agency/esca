import { createFileRoute, Outlet, Link, useLocation } from '@tanstack/react-router'
import { FileText, Code, Settings, Server, ArrowLeft } from 'lucide-react'
import { DeepOceanBackground } from '../components/DeepOceanBackground'
import { EscaCursor } from '../components/EscaCursor'

export const Route = createFileRoute('/docs')({
  component: DocsLayout,
})

function DocsLayout() {
  const location = useLocation()

  return (
    <div className="flex h-screen w-full bg-abyss-900 text-text-primary relative overflow-hidden">
      <DeepOceanBackground />
      <EscaCursor />

      {/* Docs Sidebar */}
      <aside className="w-64 border-r border-trench-border bg-abyss-900/40 backdrop-blur-md p-4 space-y-4 shrink-0 flex flex-col z-10">
        <div className="mb-6 px-2">
          <Link to="/" className="inline-flex items-center gap-2 text-text-muted hover:text-bio-cyan text-sm mb-6 transition-colors">
            <ArrowLeft size={16} />
            Back to Home
          </Link>
          <h2 className="text-lg font-bold text-text-primary flex items-center gap-2">
            <FileText size={20} className="text-bio-cyan" />
            Documentation
          </h2>
          <p className="text-xs text-text-muted mt-1">Esca Technical Hub</p>
        </div>

        <nav className="space-y-1 flex-1">
          <DocLink to="/docs/api" icon={<Server size={18} />} label="REST API" isActive={location.pathname === '/docs/api'} />
          <DocLink to="/docs/sdk" icon={<Code size={18} />} label="Python SDK" isActive={location.pathname === '/docs/sdk'} />
          <DocLink to="/docs/mcp" icon={<Settings size={18} />} label="MCP Server" isActive={location.pathname === '/docs/mcp'} />
        </nav>
      </aside>

      {/* Docs Content */}
      <main className="flex-1 bg-abyss-800/20 backdrop-blur-sm overflow-hidden relative border-l-0 border-trench-border z-10 flex flex-col">
        <div className="flex-1 overflow-y-auto custom-scrollbar p-8 flex flex-col">
          <Outlet />
        </div>
      </main>
    </div>
  )
}

function DocLink({ to, icon, label, isActive }: { to: string; icon: React.ReactNode; label: string; isActive: boolean }) {
  return (
    <Link
      to={to}
      className={`flex items-center gap-3 px-3 py-2.5 rounded-lg transition-all text-sm font-medium border ${
        isActive
          ? 'bg-bio-cyan/10 text-bio-cyan border-bio-cyan/30 shadow-[0_0_15px_rgba(0,255,204,0.1)]'
          : 'text-text-muted hover:text-text-primary hover:bg-abyss-700/50 border-transparent'
      }`}
    >
      <span className={isActive ? 'text-bio-cyan drop-shadow-[0_0_8px_rgba(0,255,204,0.5)]' : ''}>
        {icon}
      </span>
      {label}
    </Link>
  )
}
