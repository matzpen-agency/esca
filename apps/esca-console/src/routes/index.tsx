import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { ArrowRight, Shield, Zap, Layers } from 'lucide-react'
import { DeepOceanBackground } from '../components/DeepOceanBackground'
import { EscaCursor } from '../components/EscaCursor'
import { useEffect } from 'react'
import { useAuth } from '../hooks/useAuth'

export const Route = createFileRoute('/')({
  component: LandingPage,
})

function LandingPage() {
  const { user, isLoading } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    if (!isLoading && user) {
      navigate({ to: '/dashboard' })
    }
  }, [user, isLoading, navigate])

  if (isLoading) {
    return null // or a loader
  }

  return (
    <div className="min-h-screen bg-abyss-900 text-text-primary relative overflow-hidden">
      <DeepOceanBackground />
      <EscaCursor />

      {/* Navbar / Logo */}
      <nav className="relative z-20 max-w-7xl mx-auto px-4 py-8 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="w-14 h-14 bg-abyss-800 rounded-lg border border-trench-border overflow-hidden shadow-2xl glow-bio">
            <img src="/logo.png" alt="Esca Logo" className="w-full h-full object-cover" />
          </div>
          <span className="text-2xl font-black tracking-tighter text-white">ESCA</span>
        </div>
        <Link to="/login" className="text-sm font-bold text-text-muted hover:text-bio-cyan transition-colors">
          Sign In
        </Link>
      </nav>

      {/* Hero Section */}
      <div className="relative z-10 max-w-7xl mx-auto px-4 pt-10 pb-20 sm:px-6 lg:px-8 flex flex-col items-center text-center">
        <div className="mb-12 animate-in fade-in zoom-in duration-1000">
          <div className="w-48 h-48 bg-abyss-800 rounded-3xl border border-bio-cyan/20 overflow-hidden shadow-[0_0_70px_rgba(5,255,255,0.2)] glow-bio relative">
            <div className="absolute inset-0 bg-bio-cyan opacity-10 blur-2xl rounded-full"></div>
            <img src="/logo.png" alt="Esca Logo Large" className="w-full h-full object-cover relative z-10" />
          </div>
        </div>

        <div className="inline-flex items-center gap-2 px-4 py-2 bg-bio-cyan/10 border border-bio-cyan/20 rounded-full text-bio-cyan text-sm font-medium mb-8 animate-in fade-in slide-in-from-bottom-4 duration-700">
          <Zap size={16} className="animate-pulse" />
          <span>Deep Tiered Context is here</span>
        </div>

        <h1 className="text-6xl md:text-8xl font-black tracking-tighter mb-8 animate-in fade-in slide-in-from-bottom-8 duration-1000">
          CONTEXT <span className="bg-gradient-to-r from-esca-glow to-bio-cyan bg-clip-text text-transparent">BEYOND</span> LIMITS
        </h1>

        <p className="max-w-2xl text-xl text-text-muted mb-12 animate-in fade-in slide-in-from-bottom-12 duration-1000 delay-200">
          Esca provides high-performance, tiered storage for AI contexts.
          Empower your agents with long-term memory and real-world tool capabilities.
        </p>

        <div className="flex flex-col sm:flex-row gap-4 animate-in fade-in slide-in-from-bottom-16 duration-1000 delay-300">
          <Link
            to="/login"
            className="flex items-center justify-center gap-2 bg-bio-cyan text-abyss-900 px-10 py-4 rounded-full font-extrabold text-lg hover:scale-105 transition-all shadow-2xl glow-bio group"
          >
            Launch Console
            <ArrowRight size={20} className="group-hover:translate-x-1 transition-transform" />
          </Link>
          <button className="flex items-center justify-center gap-2 bg-abyss-800 border border-trench-border text-text-primary px-10 py-4 rounded-full font-bold text-lg hover:bg-abyss-700 transition-all">
            View Documentation
          </button>
        </div>
      </div>

      {/* Features Grid */}
      <div className="relative z-10 max-w-7xl mx-auto px-4 py-24 sm:px-6 lg:px-8">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-8">
          <FeatureCard
            icon={<Layers className="text-bio-cyan" size={32} />}
            title="Tiered Storage"
            description="Adaptive data placement across high-speed Redis, scalable MongoDB, and archival S3 tiers."
          />
          <FeatureCard
            icon={<Zap className="text-esca-glow" size={32} />}
            title="Developer SDK"
            description="Full-featured SDKs for Python and TypeScript to integrate deep context into any application."
          />
          <FeatureCard
            icon={<Shield className="text-bio-cyan" size={32} />}
            title="MCP for AI Tools"
            description="Model Context Protocol support to equip your AI agents with persistent memory and tool access."
          />
        </div>
      </div>

      {/* Footer */}
      <footer className="relative z-10 border-t border-trench-border bg-abyss-900/50 backdrop-blur-md py-12">
        <div className="max-w-7xl mx-auto px-4 text-center text-text-muted text-sm">
          <p>© 2026 Esca Systems. Deep tiered context for the AI era.</p>
        </div>
      </footer>
    </div>
  )
}

function FeatureCard({ icon, title, description }: { icon: React.ReactNode; title: string; description: string }) {
  return (
    <div className="p-8 bg-abyss-800/40 backdrop-blur-xl border border-trench-border rounded-2xl hover:border-bio-cyan/30 transition-all group">
      <div className="mb-6 p-4 bg-abyss-900 w-fit rounded-xl border border-trench-border group-hover:scale-110 transition-transform">
        {icon}
      </div>
      <h3 className="text-xl font-bold mb-4">{title}</h3>
      <p className="text-text-muted leading-relaxed">{description}</p>
    </div>
  )
}
