import { createFileRoute, Link, useNavigate } from '@tanstack/react-router'
import { ArrowRight, Shield, Zap, Layers, Sparkles } from 'lucide-react'
import { DeepOceanBackground } from '../components/DeepOceanBackground'
import { EscaCursor } from '../components/EscaCursor'
import { useEffect } from 'react'
import { useAuth } from '../hooks/useAuth'
import { Logo } from '../components/Logo'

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
    return null
  }

  return (
    <div className="min-h-screen bg-transparent text-text-primary relative overflow-hidden">
      <DeepOceanBackground />
      <EscaCursor />

      {/* Decorative Snow/Bubble Glow Effects */}
      <SnowBubbles />

      {/* Navbar / Logo */}
      <nav className="relative z-20 max-w-7xl mx-auto px-6 py-8 flex items-center justify-between">
        <Logo size="lg" />
        <Link to="/login" className="text-sm font-bold text-text-muted hover:text-bio-cyan transition-all hover:scale-105 px-6 py-2 bg-abyss-800/50 rounded-full border border-trench-border backdrop-blur-md">
          Sign In
        </Link>
      </nav>

      {/* Hero Section */}
      <div className="relative z-10 max-w-7xl mx-auto px-4 pt-10 pb-20 sm:px-6 lg:px-8 flex flex-col items-center text-center">
        <div className="mb-12 animate-in fade-in zoom-in duration-1000 relative group">
          <div className="w-56 h-56 bg-abyss-800 rounded-[2.5rem] overflow-hidden relative transition-all duration-700 group hover:scale-105 hover:shadow-[0_0_50px_rgba(253,224,71,0.3)]">
            <img src="/logo.png" alt="Esca Logo Large" className="w-full h-full object-cover relative z-10" />
          </div>
        </div>

        <div className="inline-flex items-center gap-2 px-4 py-2 bg-bio-cyan/10 border border-bio-cyan/20 rounded-full text-bio-cyan text-sm font-bold mb-8 animate-in fade-in slide-in-from-bottom-4 duration-700 shadow-[0_0_20px_rgba(5,255,255,0.1)]">
          <Sparkles size={16} className="animate-pulse" />
          <span className="uppercase tracking-widest text-[10px]">Deep Tiered Context is here</span>
        </div>

        <h1 className="text-6xl md:text-8xl font-black tracking-tighter mb-8 animate-in fade-in slide-in-from-bottom-8 duration-1000">
          CONTEXT <span className="bg-gradient-to-r from-esca-glow via-bio-cyan to-esca-glow bg-[length:200%_auto] animate-shimmer bg-clip-text text-transparent">BEYOND</span> LIMITS
        </h1>

        <p className="max-w-2xl text-xl text-text-muted mb-12 animate-in fade-in slide-in-from-bottom-12 duration-1000 delay-200 leading-relaxed">
          Esca provides high-performance, tiered storage for AI contexts.
          Empower your agents with long-term memory and real-world tool capabilities.
        </p>

        <div className="flex flex-col sm:flex-row gap-6 animate-in fade-in slide-in-from-bottom-16 duration-1000 delay-300">
          <Link
            to="/login"
            className="flex items-center justify-center gap-2 bg-bio-cyan text-abyss-900 px-12 py-5 rounded-full font-black text-xl hover:scale-105 transition-all shadow-[0_0_40px_rgba(5,255,255,0.3)] glow-bio group relative overflow-hidden"
          >
            <div className="absolute inset-0 bg-gradient-to-r from-transparent via-white/20 to-transparent -translate-x-full group-hover:translate-x-full transition-transform duration-500"></div>
            Launch Console
            <ArrowRight size={22} className="group-hover:translate-x-1 transition-transform" />
          </Link>
          <Link to="/docs" className="flex items-center justify-center gap-2 bg-abyss-800/50 backdrop-blur-md border border-trench-border text-text-primary px-12 py-5 rounded-full font-bold text-xl hover:bg-abyss-700 transition-all hover:border-bio-cyan/30">
            View Documentation
          </Link>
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
      <footer className="relative z-10 border-t border-trench-border bg-abyss-900/50 backdrop-blur-md py-16">
        <div className="max-w-7xl mx-auto px-4 flex flex-col items-center gap-8 text-center">
          <Logo size="sm" />
          <div className="text-text-muted text-sm space-y-2">
            <p>© 2026 Esca Systems. Deep tiered context for the AI era.</p>
          </div>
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

function SnowBubbles() {
  return (
    <div className="absolute inset-0 pointer-events-none overflow-hidden z-0">
      {/* Group 1: Top Left */}
      <div className="absolute top-[15%] left-[10%] w-64 h-64 bg-bio-cyan/20 blur-[80px] rounded-full animate-pulse-slow"></div>
      <div className="absolute top-[20%] left-[12%] w-16 h-16 bg-bio-cyan/30 blur-[30px] rounded-full animate-pulse-slow"></div>
      
      {/* Group 2: Middle Right */}
      <div className="absolute top-[40%] right-[15%] w-80 h-80 bg-esca-glow/15 blur-[100px] rounded-full animate-pulse-slow [animation-delay:2s]"></div>
      <div className="absolute top-[45%] right-[18%] w-20 h-20 bg-esca-glow/25 blur-[40px] rounded-full animate-pulse-slow [animation-delay:2s]"></div>

      {/* Group 3: Lower Left */}
      <div className="absolute bottom-[30%] left-[20%] w-56 h-56 bg-bio-cyan/20 blur-[70px] rounded-full animate-pulse-slow [animation-delay:4s]"></div>
      <div className="absolute bottom-[35%] left-[22%] w-12 h-12 bg-bio-cyan/30 blur-[25px] rounded-full animate-pulse-slow [animation-delay:4s]"></div>

      {/* Group 4: Middle Left (Lower) */}
      <div className="absolute top-[70%] left-[5%] w-72 h-72 bg-esca-glow/10 blur-[90px] rounded-full animate-pulse-slow [animation-delay:1s]"></div>
      <div className="absolute top-[75%] left-[7%] w-16 h-16 bg-esca-glow/20 blur-[30px] rounded-full animate-pulse-slow [animation-delay:1s]"></div>

      {/* Group 5: Top Right */}
      <div className="absolute top-[25%] right-[5%] w-48 h-48 bg-bio-cyan/15 blur-[60px] rounded-full animate-pulse-slow [animation-delay:3s]"></div>
      <div className="absolute top-[30%] right-[7%] w-14 h-14 bg-bio-cyan/25 blur-[25px] rounded-full animate-pulse-slow [animation-delay:3s]"></div>

      {/* Group 6: Lower Right */}
      <div className="absolute bottom-[10%] right-[20%] w-96 h-96 bg-bio-cyan/10 blur-[110px] rounded-full animate-pulse-slow [animation-delay:5s]"></div>
      <div className="absolute bottom-[15%] right-[22%] w-24 h-24 bg-bio-cyan/20 blur-[45px] rounded-full animate-pulse-slow [animation-delay:5s]"></div>
    </div>
  )
}
