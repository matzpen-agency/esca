import { useState, useMemo } from 'react'
import { createFileRoute, redirect } from '@tanstack/react-router'
import { Activity, Database, Zap, Key, HardDrive, BarChart3, TrendingUp, Search, Edit2, Save, X, Settings, Loader2, Users } from 'lucide-react'
import { useStats, useHealth, useProjects, useUpdateProject, useUsers, useUpdateUser } from '../api/queries'
import { useFormatBytes } from '../hooks/useFormatBytes'
import type { Project, User } from '../api/types'

export const Route = createFileRoute('/admin')({
  beforeLoad: ({ context }) => {
    // Wait for auth to finish loading before making a decision
    if (context.auth.isLoading) return
    
    if (!context.auth.user?.is_admin) {
      throw redirect({ to: '/dashboard'})
    }
  },
  component: AdminPage,
})


function AdminPage() {
  const { formatBytes } = useFormatBytes()
  const { data: stats, isLoading: statsLoading } = useStats()
  const { data: health, isLoading: healthLoading } = useHealth()

  // No top-level loading check - each component handles its own state


  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="flex flex-col gap-1">
        <h2 className="text-3xl font-bold tracking-tight text-white">Administration</h2>
        <p className="text-text-muted">System-wide metrics and infrastructure health.</p>
      </div>

      {/* Global Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
        <MetricCard 
          title="Total Projects" 
          value={stats?.total_projects} 
          isLoading={statsLoading}
          icon={<Database size={20} />} 
          color="text-bio-cyan"
        />
        <MetricCard 
          title="Active API Keys" 
          value={stats?.total_keys} 
          isLoading={statsLoading}
          icon={<Key size={20} />} 
          color="text-esca-glow"
        />
        <MetricCard 
          title="Total Storage" 
          value={stats ? formatBytes(stats.total_storage_bytes) : undefined} 
          isLoading={statsLoading}
          icon={<HardDrive size={20} />} 
          color="text-bio-cyan"
        />
        <MetricCard 
          title="System Status" 
          value={health?.status?.toUpperCase()} 
          isLoading={healthLoading}
          icon={<Activity size={20} />} 
          color={health?.status === 'healthy' ? 'text-bio-cyan' : health?.status === 'degraded' ? 'text-orange-400' : 'text-esca-glow'}
        />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Storage Usage by Project */}
        <div className="lg:col-span-2 flex flex-col">
          <div className="bg-abyss-800 border border-trench-border rounded-md p-6 flex-1">
            <div className="flex items-center justify-between mb-6">
              <h3 className="text-xl font-bold flex items-center gap-2">
                <BarChart3 size={20} className="text-bio-cyan" />
                Storage Usage by Project
              </h3>
            </div>
            
            <div className="space-y-4">
              {statsLoading ? (
                <div className="space-y-4">
                  {[1, 2, 3].map(i => <div key={i} className="h-12 bg-abyss-900/50 animate-pulse rounded border border-trench-border/50" />)}
                </div>
              ) : (
                <>
                  {stats?.projects_by_usage.map((p) => {
                    const percentage = stats.total_storage_bytes > 0 
                      ? (p.storage_bytes / stats.total_storage_bytes) * 100 
                      : 0
                    return (
                      <div key={p.id} className="space-y-2">
                        <div className="flex justify-between text-sm">
                          <span className="font-medium">{p.name}</span>
                          <span className="text-text-muted font-mono">{formatBytes(p.storage_bytes)}</span>
                        </div>
                        <div className="h-2 bg-abyss-900 rounded-full overflow-hidden border border-trench-border">
                          <div 
                            className="h-full bg-bio-cyan glow-bio rounded-full transition-all duration-1000" 
                            style={{ width: `${percentage}%` }}
                          />
                        </div>
                      </div>
                    )
                  })}
                  {stats?.projects_by_usage.length === 0 && (
                    <p className="text-center py-10 text-text-muted">No data available.</p>
                  )}
                </>
              )}
            </div>
          </div>
        </div>

        {/* Infrastructure Health */}
        <div className="space-y-6">
          <div className="bg-abyss-800 border border-trench-border rounded-md p-6">
            <h3 className="text-xl font-bold mb-6 flex items-center gap-2">
              <Zap size={20} className="text-esca-glow" />
              Service Pings
            </h3>
            <div className="space-y-4">
              <HealthItem label="PostgreSQL" status={healthLoading ? 'loading' : health?.postgres} error={health?.postgres_error} />
              <HealthItem label="Redis" status={healthLoading ? 'loading' : health?.redis} error={health?.redis_error} />
              <HealthItem label="MongoDB" status={healthLoading ? 'loading' : health?.mongo} error={health?.mongo_error} />
              <HealthItem label="S3 Object Store" status={healthLoading ? 'loading' : health?.s3} error={health?.s3_error} />
            </div>
          </div>
          
          <div className="bg-abyss-800 border border-trench-border rounded-md p-6">
             <h3 className="text-xl font-bold mb-4 flex items-center gap-2">
              <TrendingUp size={20} className="text-bio-cyan" />
              Tier Distribution
            </h3>
            <div className="space-y-3">
              {statsLoading ? (
                <div className="space-y-3">
                  {[1, 2, 3].map(i => <div key={i} className="h-8 bg-abyss-900/50 animate-pulse rounded border border-trench-border/30" />)}
                </div>
              ) : (
                Object.entries(stats?.tier_distribution || {}).map(([tier, size]) => (
                  <div key={tier} className="flex items-center justify-between">
                    <span className="text-sm uppercase tracking-wider text-text-muted">{tier}</span>
                    <span className="text-sm font-mono">{formatBytes(size as number)}</span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </div>
      
      {/* Project Management */}
      <ProjectManagement />

      {/* User Management */}
      <UserList />
    </div>
  )
}

function UserList() {
  const { data: users, isLoading } = useUsers()
  const updateUser = useUpdateUser()
  const [search, setSearch] = useState('')

  const handleToggleAdmin = async (user: User) => {
    const action = user.is_admin ? 'revoke admin privileges from' : 'grant admin privileges to'
    if (!window.confirm(`Are you sure you want to ${action} ${user.email}?`)) {
      return
    }

    try {
      await updateUser.mutateAsync({
        id: user.id,
        is_admin: !user.is_admin
      })
    } catch (err) {
      console.error('Failed to update user admin status:', err)
      alert('Failed to update user status.')
    }
  }

  const filteredUsers = useMemo(() => {
    if (!users) return []
    return users.filter((u) => 
      u.email.toLowerCase().includes(search.toLowerCase()) || 
      (u.full_name && u.full_name.toLowerCase().includes(search.toLowerCase()))
    )
  }, [users, search])

  if (isLoading) return <div className="flex justify-center p-12"><Loader2 className="animate-spin text-bio-cyan" /></div>

  return (
    <div className="bg-abyss-800 border border-trench-border rounded-md p-6 space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <h3 className="text-xl font-bold flex items-center gap-2">
          <Users size={20} className="text-bio-cyan" />
          Global User Directory
        </h3>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" size={16} />
          <input 
            type="text" 
            placeholder="Search users..." 
            className="bg-abyss-900 border border-trench-border rounded-md py-2 pl-10 pr-4 text-sm focus:outline-none focus:border-bio-cyan w-full md:w-64"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left">
          <thead>
            <tr className="text-text-muted text-xs uppercase tracking-wider border-b border-trench-border">
              <th className="pb-3 font-medium">User</th>
              <th className="pb-3 font-medium">Provider</th>
              <th className="pb-3 font-medium">Admin</th>
              <th className="pb-3 font-medium">Joined</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-trench-border/50">
            {filteredUsers.map((user: User) => (
              <tr key={user.id} className="group hover:bg-abyss-900/30 transition-colors">
                <td className="py-4">
                  <div className="font-medium text-white">{user.full_name || 'No Name'}</div>
                  <div className="text-xs text-text-muted">{user.email}</div>
                </td>
                <td className="py-4">
                  <span className="text-xs px-2 py-1 bg-abyss-900 border border-trench-border rounded uppercase tracking-tighter">
                    {user.provider}
                  </span>
                </td>
                <td className="py-4">
                  <button 
                    onClick={() => handleToggleAdmin(user)}
                    disabled={updateUser.isPending}
                    className={`text-xs font-bold px-3 py-1.5 rounded-full transition-all flex items-center gap-2 ${
                      user.is_admin 
                        ? 'text-bio-cyan bg-bio-cyan/10 border border-bio-cyan/30 glow-bio hover:bg-bio-cyan/20' 
                        : 'text-text-muted bg-abyss-900 border border-trench-border hover:border-bio-cyan/50 hover:text-white'
                    }`}
                  >
                    <span className={`w-1.5 h-1.5 rounded-full ${user.is_admin ? 'bg-bio-cyan glow-bio' : 'bg-text-muted'}`}></span>
                    {user.is_admin ? 'ADMIN' : 'USER'}
                  </button>
                </td>
                <td className="py-4 text-sm text-text-muted">
                  {new Date(user.created_at).toLocaleDateString()}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function ProjectManagement() {
  const { data: projects, isLoading } = useProjects()
  const [search, setSearch] = useState('')
  const [editingId, setEditingId] = useState<string | null>(null)
  const [editValue, setEditValue] = useState('')
  const updateProject = useUpdateProject()

  const filteredProjects = useMemo(() => {
    if (!projects) return []
    return projects
      .filter((p: Project) => 
        p.name.toLowerCase().includes(search.toLowerCase()) || 
        p.id?.toLowerCase().includes(search.toLowerCase())
      )
  }, [projects, search])

  const handleEdit = (project: Project) => {
    setEditingId(project.id || null)
    // Convert bytes to GB for editing
    setEditValue((project.quota_bytes / (1024 ** 3)).toString())
  }

  const handleSave = async (id: string) => {
    const quotaGB = parseFloat(editValue)
    if (isNaN(quotaGB)) return
    
    if (quotaGB < 0) {
      alert('Quota must be at least 0 GB')
      return
    }
    
    try {
      await updateProject.mutateAsync({
        id,
        quota_bytes: Math.floor(quotaGB * (1024 ** 3))
      })
      setEditingId(null)
    } catch (err) {
      console.error('Failed to update project quota:', err)
      alert('Failed to update project quota. Please try again.')
    }
  }

  if (isLoading) return null

  return (
    <div className="bg-abyss-800 border border-trench-border rounded-md p-6 space-y-6">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <h3 className="text-xl font-bold flex items-center gap-2">
          <Settings size={20} className="text-bio-cyan" />
          Project Resource Management
        </h3>
        <div className="relative">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" size={16} />
          <input 
            type="text" 
            placeholder="Search projects..." 
            className="bg-abyss-900 border border-trench-border rounded-md py-2 pl-10 pr-4 text-sm focus:outline-none focus:border-bio-cyan w-full md:w-64"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left">
          <thead>
            <tr className="text-text-muted text-xs uppercase tracking-wider border-b border-trench-border">
              <th className="pb-3 font-medium">Project Name</th>
              <th className="pb-3 font-medium">ID</th>
              <th className="pb-3 font-medium">Current Quota</th>
              <th className="pb-3 font-medium text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-trench-border/50">
            {filteredProjects.map((project) => (
              <tr key={project.id} className="group hover:bg-abyss-900/30 transition-colors">
                <td className="py-4 font-medium text-white">{project.name}</td>
                <td className="py-4 font-mono text-xs text-text-muted">{project.id}</td>
                <td className="py-4">
                  {editingId === project.id ? (
                    <div className="flex items-center gap-2">
                      <input 
                        type="number" 
                        min="0"
                        step="0.1"
                        className="w-20 px-2 py-1 bg-surface-alt border border-white/10 rounded text-sm text-text-primary focus:outline-none focus:border-bio-cyan"
                        value={editValue}
                        onChange={(e) => setEditValue(e.target.value)}
                        autoFocus
                      />
                      <span className="text-xs text-text-muted font-bold">GB</span>
                    </div>
                  ) : (
                    <span className="text-sm text-text-primary font-mono">
                      {(project.quota_bytes / (1024 ** 3)).toFixed(1)} GB
                    </span>
                  )}
                </td>
                <td className="py-4 text-right">
                  {editingId === project.id ? (
                    <div className="flex items-center justify-end gap-2">
                      <button 
                        onClick={() => project.id && handleSave(project.id)}
                        disabled={updateProject.isPending || !project.id}
                        className="p-1.5 bg-bio-cyan/10 text-bio-cyan rounded hover:bg-bio-cyan/20 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
                        title="Save Changes"
                      >
                        {updateProject.isPending ? (
                          <Loader2 size={16} className="animate-spin" />
                        ) : (
                          <Save size={16} />
                        )}
                      </button>
                      <button 
                        onClick={() => setEditingId(null)}
                        className="p-1.5 bg-esca-glow/10 text-esca-glow rounded hover:bg-esca-glow/20 transition-colors"
                        title="Cancel"
                      >
                        <X size={16} />
                      </button>
                    </div>
                  ) : (
                    <button 
                      onClick={() => handleEdit(project)}
                      className="p-1.5 text-text-muted hover:text-bio-cyan hover:bg-bio-cyan/10 rounded transition-all"
                      title="Edit Quota"
                    >
                      <Edit2 size={16} />
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {filteredProjects.length === 0 && (
              <tr>
                <td colSpan={4} className="py-10 text-center text-text-muted italic">
                  No projects found matching your search.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function MetricCard({ title, value, icon, color, isLoading }: { title: string, value?: string | number, icon: React.ReactNode, color: string, isLoading?: boolean }) {
  return (
    <div className="bg-abyss-800 border border-trench-border rounded-md p-6 relative overflow-hidden group hover:border-bio-cyan/30 transition-all">
      <div className={`absolute top-0 right-0 p-3 opacity-10 group-hover:opacity-20 transition-all ${color}`}>
        {icon}
      </div>
      <p className="text-sm font-medium text-text-muted mb-2 uppercase tracking-widest">{title}</p>
      {isLoading ? (
        <div className="h-8 w-24 bg-abyss-900 animate-pulse rounded border border-trench-border/50" />
      ) : (
        <p className="text-2xl font-bold text-text-primary">{value ?? '---'}</p>
      )}
    </div>
  )
}

function HealthItem({ label, status, error }: { label: string, status?: string, error?: string | null }) {
  if (status === 'loading') {
    return (
      <div className="flex items-center justify-between p-3 bg-abyss-900/50 border border-trench-border rounded-md animate-pulse">
        <span className="text-sm font-medium text-text-muted">{label}</span>
        <div className="w-20 h-4 bg-abyss-800 rounded"></div>
      </div>
    )
  }

  const isUp = status === 'up'
  const isDisabled = status === 'disabled'
  
  return (
    <div 
      className={`flex items-center justify-between p-3 bg-abyss-900/50 border border-trench-border rounded-md transition-all ${isDisabled ? 'opacity-50 grayscale' : ''} ${!isUp && !isDisabled ? 'hover:border-esca-glow/50 cursor-help' : ''}`}
      title={!isUp && !isDisabled ? (error ? `Error: ${error}` : 'Error: Service is unreachable or failed ping') : undefined}
    >
      <span className="text-sm font-medium">{label}</span>
      <span className={`flex items-center gap-1.5 text-xs font-bold ${isUp ? 'text-bio-cyan' : isDisabled ? 'text-text-muted' : 'text-esca-glow'}`}>
        <span className={`w-2 h-2 rounded-full ${isUp ? 'bg-bio-cyan glow-bio' : isDisabled ? 'bg-text-muted' : 'bg-esca-glow glow-esca'} ${isUp || isDisabled ? '' : 'animate-pulse'}`}></span>
        {isUp ? 'OPERATIONAL' : isDisabled ? 'DISABLED' : 'DOWN'}
      </span>
    </div>
  )
}
