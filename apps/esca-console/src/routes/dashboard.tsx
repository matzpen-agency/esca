import { createFileRoute, Link } from '@tanstack/react-router'
import { Server, Database, Save, HardDrive, ArrowUpRight, Clock } from 'lucide-react'
import { useStats } from '../api/queries'
import { useFormatBytes } from '../hooks/useFormatBytes'

export const Route = createFileRoute('/dashboard')({
  component: Dashboard,
})

function Dashboard() {
  const { formatBytes } = useFormatBytes()
  const { data: stats, isLoading } = useStats()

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
            <Link
              to="/pointers"
              search={{ project_id: undefined }}
              className="text-bio-cyan text-sm hover:underline flex items-center gap-1 font-medium transition-all hover:gap-2">
              View all pointers <ArrowUpRight size={14} />
            </Link>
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
        <div className="bg-abyss-800 border border-trench-border rounded-md p-6">
          <h3 className="text-lg font-semibold mb-6">Recent Activity</h3>
          <div className="space-y-4">
            {stats && (
              <>
                <ActivityItem 
                  title={`Monitoring ${stats.total_projects} projects`} 
                  time="Real-time" 
                  type="info" 
                />
                <ActivityItem 
                  title={`${formatBytes(stats.total_storage_bytes)} synchronized`} 
                  time="Just now" 
                  type="success" 
                />
                <ActivityItem 
                  title={`${stats.total_keys} API keys active`} 
                  time="Active" 
                  type="success" 
                />
              </>
            )}
            {!stats && (
              <p className="text-sm text-text-muted italic">Initializing monitoring...</p>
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

function ActivityItem({ title, time, type }: { title: string; time: string; type: 'success' | 'warning' | 'info' }) {
  const dotColor = {
    success: 'bg-bio-cyan',
    warning: 'bg-esca-glow',
    info: 'bg-text-muted'
  }[type]

  const glowClass = {
    success: 'glow-bio',
    warning: 'glow-esca',
    info: ''
  }[type]

  return (
    <div className="flex items-center justify-between py-2 border-b border-trench-border/30 last:border-0 hover:bg-abyss-700/50 px-2 -mx-2 rounded transition-all">
      <div className="flex items-center gap-3">
        <div className={`w-2 h-2 rounded-full ${dotColor} ${glowClass}`}></div>
        <span className="text-sm text-text-primary">{title}</span>
      </div>
      <div className="flex items-center gap-1 text-text-muted text-xs">
        <Clock size={12} />
        {time}
      </div>
    </div>
  )
}

function ActivityIcon({ className, size }: { className?: string; size?: number }) {
  return <Server className={className} size={size} />
}
