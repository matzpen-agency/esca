import { createFileRoute, Link } from '@tanstack/react-router'
import { Server, Database, Save, HardDrive, ArrowUpRight, Clock } from 'lucide-react'
import { useStats, usePointers } from '../api/queries'
import { useFormatBytes } from '../hooks/useFormatBytes'
import { useMemo } from 'react'
import { formatTimeAgo } from '../utils/date'

export const Route = createFileRoute('/dashboard')({
  component: Dashboard,
})

function Dashboard() {
  const { formatBytes } = useFormatBytes()
  const { data: stats, isLoading: statsLoading } = useStats()
  const { data: pointers, isLoading: pointersLoading } = usePointers(undefined, 10)

  const projectMap = useMemo(() => {
    const map: Record<string, string> = {}
    stats?.projects_by_usage.forEach(p => {
      map[p.id] = p.name
    })
    return map
  }, [stats])

  const isLoading = statsLoading || pointersLoading

  if (isLoading) {
    return (
      <div className="flex justify-center py-20">
        <div className="w-8 h-8 border-2 border-bio-cyan border-t-transparent rounded-full animate-spin"></div>
      </div>
    )
  }

  const tierDistribution = stats?.tier_distribution || { redis: 0, mongo: 0, s3: 0 }
  const totalStorage = stats?.total_storage_bytes || 0

  const getPercentage = (value: number) => {
    if (totalStorage === 0) return 0
    return Math.round((value / totalStorage) * 100)
  }


  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="flex flex-col gap-1">
        <h2 className="text-3xl font-bold tracking-tight">System Global</h2>
        <p className="text-text-muted">Real-time overview of tiered context and compute status.</p>
      </div>

      {/* Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <MetricCard
          title="Total Projects"
          value={stats?.total_projects.toString() || '0'}
          change="Real-time"
          icon={<Database className="text-bio-cyan" size={20} />}
        />
        <MetricCard
          title="Active API Keys"
          value={stats?.total_keys.toString() || '0'}
          change="Real-time"
          icon={<HardDrive className="text-esca-glow" size={20} />}
        />
        <MetricCard
          title="Total Storage"
          value={formatBytes(totalStorage)}
          change="Aggregate"
          icon={<Save className="text-bio-cyan" size={20} />}
        />
        <MetricCard
          title="Compute Status"
          value="Healthy"
          change="Stable"
          icon={<ActivityIcon className="text-esca-glow" size={20} />}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Tier Distribution */}
        <div className="lg:col-span-2 bg-abyss-800 border border-trench-border rounded-md p-6">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-lg font-semibold">Tiered Storage Distribution</h3>
          </div>

          <div className="space-y-6">
            <TierProgressBar
              label="Tier 1: Redis (High Speed)"
              percentage={getPercentage(tierDistribution.redis)}
              colorClassName="bg-esca-glow"
              glowClassName="glow-esca"
            />
            <TierProgressBar
              label="Tier 2: MongoDB (Reef)"
              percentage={getPercentage(tierDistribution.mongo)}
              colorClassName="bg-bio-cyan"
              glowClassName="glow-bio"
            />
            <TierProgressBar
              label="Tier 3: MinIO / S3 (Abyss)"
              percentage={getPercentage(tierDistribution.s3)}
              colorClassName="bg-trench-border"
            />
          </div>

          <div className="mt-8 grid grid-cols-3 gap-4 pt-6 border-t border-trench-border">
            <div className="text-center">
              <p className="text-text-muted text-xs uppercase tracking-wider mb-1">In-Memory</p>
              <p className="font-mono text-lg text-esca-glow">{formatBytes(tierDistribution.redis)}</p>
            </div>
            <div className="text-center">
              <p className="text-text-muted text-xs uppercase tracking-wider mb-1">Document</p>
              <p className="font-mono text-lg text-bio-cyan">{formatBytes(tierDistribution.mongo)}</p>
            </div>
            <div className="text-center">
              <p className="text-text-muted text-xs uppercase tracking-wider mb-1">Object</p>
              <p className="font-mono text-lg text-text-primary">{formatBytes(tierDistribution.s3)}</p>
            </div>
          </div>
        </div>

        {/* Recent Activity */}
        <div className="bg-abyss-800 border border-trench-border rounded-md p-6 flex flex-col h-full">
          <div className="flex items-center justify-between mb-6">
            <h3 className="text-lg font-semibold">Recent Activity</h3>
            <Link
              to="/pointers"
              search={{ project_id: undefined }}
              className="text-bio-cyan text-xs hover:underline flex items-center gap-1 font-medium transition-all hover:gap-2">
              View all <ArrowUpRight size={12} />
            </Link>
          </div>
          
          <div className="space-y-3 flex-1 overflow-y-auto pr-1 custom-scrollbar">
            {pointers && pointers.length > 0 ? (
              pointers.map((pointer) => (
                <PointerActivityCard 
                  key={pointer.esca_id}
                  pointer={pointer}
                  projectName={projectMap[pointer.project_id] || 'Unknown Project'}
                  formatBytes={formatBytes}
                />
              ))
            ) : !isLoading ? (
              <div className="h-full flex flex-col items-center justify-center text-center py-10 opacity-50">
                <Clock size={32} className="mb-2 text-text-muted" />
                <p className="text-sm">No activity recorded yet.</p>
              </div>
            ) : (
              <div className="space-y-3">
                {[1, 2, 3].map(i => <div key={i} className="h-20 bg-abyss-900 animate-pulse rounded-md border border-trench-border/50" />)}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

function MetricCard({ title, value, change, icon }: { title: string; value: string; change: string; icon: React.ReactNode }) {
  return (
    <div className="bg-abyss-800 border border-trench-border rounded-md p-6 hover:bg-abyss-700 transition-all cursor-default group">
      <div className="flex items-center justify-between mb-4">
        <div className="w-10 h-10 bg-abyss-900 rounded-md border border-trench-border flex items-center justify-center group-hover:border-bio-cyan/30 transition-all">
          {icon}
        </div>
        <span className="text-xs font-medium text-text-muted bg-abyss-900 px-2 py-1 rounded border border-trench-border">{change}</span>
      </div>
      <div>
        <p className="text-sm font-medium text-text-muted mb-1">{title}</p>
        <p className="text-2xl font-bold tracking-tight">{value}</p>
      </div>
    </div>
  )
}

function TierProgressBar({ label, percentage, colorClassName, glowClassName }: { label: string; percentage: number; colorClassName: string; glowClassName?: string }) {
  return (
    <div className="space-y-2">
      <div className="flex justify-between text-sm">
        <span className="text-text-primary font-medium">{label}</span>
        <span className="text-text-muted font-mono">{percentage}%</span>
      </div>
      <div className="h-2 bg-abyss-900 rounded-full overflow-hidden border border-trench-border/50">
        <div
          className={`h-full ${colorClassName} ${glowClassName || ''} rounded-full transition-all duration-1000`}
          style={{ width: `${percentage}%` }}
        />
      </div>
    </div>
  )
}

function PointerActivityCard({ pointer, projectName, formatBytes }: { pointer: any, projectName: string, formatBytes: (b: number) => string }) {
  const tierColors = (({
    redis: 'text-esca-glow border-esca-glow/20 bg-esca-glow/5',
    mongo: 'text-bio-cyan border-bio-cyan/20 bg-bio-cyan/5',
    s3: 'text-text-primary border-trench-border bg-abyss-900'
  } as Record<string, string>)[pointer.tier]) || 'text-text-muted border-trench-border bg-abyss-900'

  const tierLabels = (({
    redis: 'T1: Redis',
    mongo: 'T2: Mongo',
    s3: 'T3: Abyss'
  } as Record<string, string>)[pointer.tier]) || pointer.tier

  return (
    <div className="group bg-abyss-900/50 border border-trench-border rounded-lg p-3 hover:border-bio-cyan/30 transition-all hover:bg-abyss-700/30">
      <div className="flex items-start justify-between mb-2">
        <div className="flex flex-col gap-0.5">
          <span className="text-xs font-bold text-text-primary truncate max-w-[140px] group-hover:text-bio-cyan transition-colors">
            {projectName}
          </span>
          <span className="text-[10px] font-mono text-text-muted">
            {pointer.esca_id?.slice(0, 8)}...
          </span>
        </div>
        <div className={`text-[9px] font-black uppercase tracking-tighter px-1.5 py-0.5 rounded border ${tierColors}`}>
          {tierLabels}
        </div>
      </div>
      
      <div className="flex items-center justify-between mt-3 pt-2 border-t border-trench-border/30">
        <div className="flex items-center gap-1.5">
          <div className="w-1 h-1 rounded-full bg-bio-cyan glow-bio" />
          <span className="text-[11px] font-bold text-text-muted">
            {formatBytes(pointer.size_bytes)}
          </span>
        </div>
        <div className="flex items-center gap-1 text-text-muted text-[10px]">
          <Clock size={10} />
          <span>{formatTimeAgo(pointer.created_at)}</span>
        </div>
      </div>
    </div>
  )
}

function ActivityIcon({ className, size }: { className?: string; size?: number }) {
  return <Server className={className} size={size} />
}
