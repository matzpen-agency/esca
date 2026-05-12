import { createFileRoute, Link } from '@tanstack/react-router'
import { Server, Database, Save, HardDrive, ArrowUpRight, Clock } from 'lucide-react'
import { useStats, usePointers, useHealth } from '../api/queries'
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
  const { data: health, isLoading: healthLoading } = useHealth()

  const projectMap = useMemo(() => {
    const map: Record<string, string> = {}
    stats?.projects_by_usage.forEach(p => {
      map[p.id] = p.name
    })
    return map
  }, [stats])

  // No global loading check - components handle their own states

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
          value={stats?.total_projects.toString()}
          isLoading={statsLoading}
          change="Real-time"
          icon={<Database className="text-bio-cyan" size={20} />}
        />
        <MetricCard
          title="Active API Keys"
          value={stats?.total_keys.toString()}
          isLoading={statsLoading}
          change="Real-time"
          icon={<HardDrive className="text-esca-glow" size={20} />}
        />
        <MetricCard
          title="Total Storage"
          value={stats ? formatBytes(totalStorage) : undefined}
          isLoading={statsLoading}
          change="Aggregate"
          icon={<Save className="text-bio-cyan" size={20} />}
        />
        <MetricCard
          title="Compute Status"
          value={healthLoading ? undefined : (health?.status?.toUpperCase() || 'OFFLINE')}
          isLoading={healthLoading}
          change={health?.status === 'healthy' ? 'Stable' : 'Check Health'}
          icon={<Server className={health?.status === 'healthy' ? 'text-bio-cyan' : 'text-esca-glow'} size={20} />}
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
              status={health?.redis}
              isLoading={healthLoading}
              colorClassName="bg-esca-glow"
              glowClassName="glow-esca"
            />
            <TierProgressBar
              label="Tier 2: MongoDB (Reef)"
              percentage={getPercentage(tierDistribution.mongo)}
              status={health?.mongo}
              isLoading={healthLoading}
              colorClassName="bg-bio-cyan"
              glowClassName="glow-bio"
            />
            <TierProgressBar
              label="Tier 3: MinIO / S3 (Abyss)"
              percentage={getPercentage(tierDistribution.s3)}
              status={health?.s3}
              isLoading={healthLoading}
              colorClassName="bg-trench-border"
            />
          </div>

          <div className="mt-8 grid grid-cols-3 gap-4 pt-6 border-t border-trench-border">
            <div className="text-center">
              <p className="text-text-muted text-xs uppercase tracking-wider mb-1">In-Memory</p>
              {statsLoading ? <div className="h-6 w-16 bg-abyss-900 animate-pulse mx-auto rounded" /> : (
                <p className={`font-mono text-lg ${health?.redis === 'disabled' ? 'text-text-muted opacity-50' : 'text-esca-glow'}`}>
                  {formatBytes(tierDistribution.redis)}
                </p>
              )}
            </div>
            <div className="text-center">
              <p className="text-text-muted text-xs uppercase tracking-wider mb-1">Document</p>
              {statsLoading ? <div className="h-6 w-16 bg-abyss-900 animate-pulse mx-auto rounded" /> : (
                <p className={`font-mono text-lg ${health?.mongo === 'disabled' ? 'text-text-muted opacity-50' : 'text-bio-cyan'}`}>
                  {formatBytes(tierDistribution.mongo)}
                </p>
              )}
            </div>
            <div className="text-center">
              <p className="text-text-muted text-xs uppercase tracking-wider mb-1">Object</p>
              {statsLoading ? <div className="h-6 w-16 bg-abyss-900 animate-pulse mx-auto rounded" /> : (
                <p className={`font-mono text-lg ${health?.s3 === 'disabled' ? 'text-text-muted opacity-50' : 'text-text-primary'}`}>
                  {formatBytes(tierDistribution.s3)}
                </p>
              )}
            </div>
          </div>
        </div>

        {/* Recent Activity */}
        <div className="bg-abyss-800 border border-trench-border rounded-md p-6 flex flex-col max-h-[400px]">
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
            ) : !pointersLoading ? (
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

function MetricCard({ title, value, change, icon, isLoading }: { title: string; value?: string; change: string; icon: React.ReactNode; isLoading?: boolean }) {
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
        {isLoading ? (
          <div className="h-8 w-24 bg-abyss-900 animate-pulse rounded border border-trench-border/50" />
        ) : (
          <p className="text-2xl font-bold tracking-tight">{value ?? '---'}</p>
        )}
      </div>
    </div>
  )
}

function TierProgressBar({ label, percentage, colorClassName, glowClassName, status, isLoading }: { label: string; percentage: number; colorClassName: string; glowClassName?: string; status?: string; isLoading?: boolean }) {
  const isDisabled = status === 'disabled'
  const isDown = status === 'down'

  return (
    <div className={`space-y-2 ${isDisabled ? 'opacity-50 grayscale' : ''}`}>
      <div className="flex justify-between text-sm">
        <div className="flex items-center gap-2">
          <span className="text-text-primary font-medium">{label}</span>
          {isLoading ? (
            <div className="w-12 h-3 bg-abyss-900 animate-pulse rounded" />
          ) : (
          <span className={`text-[10px] font-bold px-1.5 rounded border ${
            status === 'up' ? 'text-bio-cyan border-bio-cyan/30' : 
            isDisabled ? 'text-text-muted border-trench-border' : 
            'text-esca-glow border-esca-glow/30'
          }`}>
              {status?.toUpperCase() || 'UNKNOWN'}
          </span>
          )}
        </div>
        <span className="text-text-muted font-mono">{percentage}%</span>
      </div>
      <div className="h-2 bg-abyss-900 rounded-full overflow-hidden border border-trench-border/50">
        <div
          className={`h-full ${isDisabled || isDown ? 'bg-abyss-700' : colorClassName} ${isDisabled || isDown ? '' : (glowClassName || '')} rounded-full transition-all duration-1000`}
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
