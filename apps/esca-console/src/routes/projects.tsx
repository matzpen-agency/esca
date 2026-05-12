import { createFileRoute, Link } from '@tanstack/react-router'
import { Database, Plus, Trash2, ShieldCheck, HardDrive, Edit2, Check, X, Users } from 'lucide-react'
import { Members } from '../components/Members'
import { useState } from 'react'
import { useProjects, useCreateProject, useDeleteProject, useUpdateProject, useCleanup } from '../api/queries'
import { useAuth } from '../hooks/useAuth'

export const Route = createFileRoute('/projects')({
  component: ProjectsPage,
})

import type { Project } from '../api/types'


function ProjectsPage() {
  const { user } = useAuth()
  const { data: projects = [], isLoading } = useProjects()
  const createProject = useCreateProject()
  const deleteProject = useDeleteProject()
  
  const { mutate: cleanup, isPending: isCleaning } = useCleanup()
  
  const [isCreating, setIsCreating] = useState(false)
  const [newProjectName, setNewProjectName] = useState('')
  const [retentionHours, setRetentionHours] = useState<number | ''>('')

  const handleCreateProject = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!newProjectName.trim()) return
    
    createProject.mutate({ 
      name: newProjectName, 
      quota_bytes: 1073741824,
      retention_hours: retentionHours === '' ? null : retentionHours
    }, {
      onSuccess: () => {
        setNewProjectName('')
        setRetentionHours('')
        setIsCreating(false)
      },
      onError: (err: any) => {
        alert(err.detail || "Failed to create project. Check retention limits.")
      }
    })
  }

  const handleRunCleanup = () => {
    if (!confirm('Run batch cleanup for all projects? Expired data will be permanently deleted.')) return
    cleanup(undefined, {
      onSuccess: (data) => {
        alert(`Cleanup complete! Purged ${data?.cleaned_count ?? 0} items.`)
      }
    })
  }


  const handleDeleteProject = async (id: string) => {
    if (!confirm('Are you sure you want to delete this project? All associated keys will be invalidated.')) return
    deleteProject.mutate(id)
  }

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="flex items-center justify-between">
        <div className="flex flex-col gap-1">
          <h2 className="text-3xl font-bold tracking-tight">Projects</h2>
          <p className="text-text-muted">Manage your Esca projects and their quotas.</p>
        </div>
        <div className="flex gap-4">
          {user?.is_admin && (
            <button 
              onClick={handleRunCleanup}
              disabled={isCleaning}
              className="border border-esca-glow/30 text-esca-glow px-4 py-2 rounded-md font-semibold flex items-center gap-2 hover:bg-esca-glow/10 transition-all disabled:opacity-50"
            >
              {isCleaning ? 'Cleaning...' : 'Run Cleanup'}
            </button>
          )}
          <button 
            onClick={() => setIsCreating(true)}
            className="bg-esca-glow text-abyss-900 px-4 py-2 rounded-md font-semibold flex items-center gap-2 hover:opacity-90 transition-all glow-esca"
          >
            <Plus size={18} /> New Project
          </button>
        </div>

      </div>

      {isCreating && (
        <div className="bg-abyss-800 border border-esca-glow/30 rounded-md p-6 animate-in slide-in-from-top duration-300">
          <h3 className="text-lg font-semibold mb-4">Create New Project</h3>
          <form onSubmit={handleCreateProject} className="flex flex-col gap-4 max-w-xl">
            <div className="flex gap-4">
              <input 
                type="text" 
                placeholder="Project Name (e.g. Production)" 
                value={newProjectName}
                onChange={(e) => setNewProjectName(e.target.value)}
                className="flex-1 bg-abyss-900 border border-trench-border rounded-md px-4 py-2 outline-none focus:border-esca-glow transition-all"
                autoFocus
                disabled={createProject.isPending}
              />
              <div className="w-48">
                <input 
                  type="number" 
                  placeholder="Retention (hrs)" 
                  value={retentionHours}
                  onChange={(e) => setRetentionHours(e.target.value === '' ? '' : parseInt(e.target.value))}
                  className="w-full bg-abyss-900 border border-trench-border rounded-md px-4 py-2 outline-none focus:border-esca-glow transition-all"
                  title="Retention period in hours (leave blank for permanent)"
                  disabled={createProject.isPending}
                />
              </div>
            </div>
            <div className="flex gap-4">
              <button 
                type="submit"
                disabled={createProject.isPending}
                className="bg-bio-cyan text-abyss-900 px-6 py-2 rounded-md font-semibold hover:opacity-90 transition-all disabled:opacity-50"
              >
                {createProject.isPending ? 'Creating...' : 'Create'}
              </button>
              <button 
                type="button"
                onClick={() => setIsCreating(false)}
                className="text-text-muted hover:text-text-primary px-4"
              >
                Cancel
              </button>
            </div>
          </form>

        </div>
      )}

      {isLoading ? (
        <div className="flex justify-center py-20">
          <div className="w-8 h-8 border-2 border-bio-cyan border-t-transparent rounded-full animate-spin"></div>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          {projects.length === 0 ? (
            <div className="col-span-full py-20 text-center border border-dashed border-trench-border rounded-md">
              <Database className="mx-auto text-text-muted mb-4 opacity-20" size={48} />
              <p className="text-text-muted">No projects found. Create your first one to get started.</p>
            </div>
          ) : (
            projects.map((project: Project) => (
              <ProjectCard 
                key={project.id} 
                project={project} 
                onDelete={() => project.id && handleDeleteProject(project.id)} 
              />
            ))
          )}
        </div>
      )}
    </div>
  )
}

function ProjectCard({ project, onDelete }: { project: Project; onDelete: () => void }) {
  const updateProject = useUpdateProject()
  const [showMembers, setShowMembers] = useState(false)
  const [isEditing, setIsEditing] = useState(false)
  const [editName, setEditName] = useState(project.name)
  const [editRetention, setEditRetention] = useState<number | ''>(project.retention_hours || '')
  
  const quotaGB = (project.quota_bytes / 1073741824).toFixed(1)
  const usedPercent = Math.min(100, (project.used_bytes / project.quota_bytes) * 100)
  
  const formatBytes = (bytes: number) => {
    if (bytes === 0) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB']
    const i = Math.floor(Math.log(bytes) / Math.log(k))
    return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i]
  }
  
  const handleUpdate = () => {
    if (!project.id) return
    updateProject.mutate({
      id: project.id,
      name: editName,
      retention_hours: editRetention === '' ? null : editRetention
    }, {
      onSuccess: () => setIsEditing(false),
      onError: (err: any) => {
        alert(err.detail || "Failed to update project. Check retention limits (1h-168h).")
      }
    })
  }

  return (
    <div className={`bg-abyss-800 border ${showMembers ? 'border-bio-cyan/50 shadow-[0_0_20px_rgba(0,255,242,0.1)]' : 'border-trench-border'} rounded-md p-6 hover:border-bio-cyan/30 transition-all group h-full flex flex-col`}>
      <div className="flex justify-between items-start mb-4">
        <div className="flex items-center gap-3 flex-1">
          <div className="w-10 h-10 bg-abyss-900 rounded-md border border-trench-border flex items-center justify-center text-bio-cyan shrink-0">
            <Database size={20} />
          </div>
          <div className="flex-1 min-h-[48px] flex flex-col justify-center">
            {isEditing ? (
              <div className="space-y-1">
                <input 
                  type="text"
                  value={editName}
                  onChange={(e) => setEditName(e.target.value)}
                  className="w-full bg-abyss-900 border border-bio-cyan/50 rounded px-2 py-1 text-sm outline-none focus:border-bio-cyan glow-bio-sm"
                  autoFocus
                />
              </div>
            ) : (
              <h3 className="font-bold text-lg leading-tight truncate">{project.name}</h3>
            )}
            <p className="text-[10px] text-text-muted font-mono mt-0.5 opacity-50">{project.id}</p>
          </div>
        </div>
        <div className="flex gap-1">
          {isEditing ? (
            <>
              <button 
                onClick={handleUpdate}
                disabled={updateProject.isPending}
                className="p-2 text-bio-cyan hover:bg-abyss-700 rounded-md transition-all"
                title="Save Changes"
              >
                <Check size={16} />
              </button>
              <button 
                onClick={() => {
                  setIsEditing(false)
                  setEditName(project.name)
                  setEditRetention(project.retention_hours || '')
                }}
                className="p-2 text-text-muted hover:text-esca-glow hover:bg-abyss-700 rounded-md transition-all"
                title="Cancel"
              >
                <X size={16} />
              </button>
            </>
          ) : (
            <>
              <button 
                onClick={() => setShowMembers(!showMembers)}
                className={`p-2 rounded-md transition-all ${showMembers ? 'text-bio-cyan bg-bio-cyan/10' : 'text-text-muted hover:text-bio-cyan hover:bg-abyss-700 opacity-0 group-hover:opacity-100'}`}
                title="Manage Members"
              >
                <Users size={16} />
              </button>
              {(project.role === 'manager') && (
                <>
                  <button 
                    onClick={() => setIsEditing(true)}
                    className="p-2 text-text-muted hover:text-bio-cyan hover:bg-abyss-700 rounded-md transition-all opacity-0 group-hover:opacity-100"
                    title="Edit Project"
                  >
                    <Edit2 size={16} />
                  </button>
                  <button 
                    onClick={onDelete}
                    className="p-2 text-text-muted hover:text-esca-glow hover:bg-abyss-700 rounded-md transition-all opacity-0 group-hover:opacity-100"
                    title="Delete Project"
                  >
                    <Trash2 size={16} />
                  </button>
                </>
              )}
            </>
          )}
        </div>
      </div>
      
      {!showMembers ? (
        <div className="space-y-4 animate-in fade-in slide-in-from-top-1 duration-300">
          <div className="flex justify-between items-end">
            <div>
              <p className="text-xs uppercase tracking-wider text-text-muted mb-1">Storage Usage</p>
              <div className="flex items-baseline gap-2">
                <p className="font-mono text-bio-cyan font-bold">{formatBytes(project.used_bytes)}</p>
                <p className="text-[10px] text-text-muted uppercase">of {quotaGB} GB</p>
              </div>
            </div>
            <div className="text-right">
              <p className="text-xs uppercase tracking-wider text-text-muted mb-1">Retention</p>
              {isEditing ? (
                 <input 
                  type="number"
                  placeholder="hrs"
                  value={editRetention}
                  onChange={(e) => setEditRetention(e.target.value === '' ? '' : parseInt(e.target.value))}
                  className="w-20 bg-abyss-900 border border-trench-border rounded px-2 py-1 text-xs outline-none focus:border-bio-cyan text-right font-mono"
                />
              ) : (
                <p className="font-mono text-esca-glow">
                  {project.retention_hours ? `${project.retention_hours}h` : 'Permanent'}
                </p>
              )}
            </div>
          </div>

          <div className="relative h-1.5 w-full bg-abyss-900 rounded-full overflow-hidden border border-trench-border/30">
            <div 
              className={`absolute top-0 left-0 h-full transition-all duration-1000 ease-out rounded-full ${
                usedPercent > 90 ? 'bg-gradient-to-r from-esca-glow to-red-500 shadow-[0_0_10px_rgba(255,107,107,0.5)]' : 
                usedPercent > 70 ? 'bg-gradient-to-r from-bio-cyan to-esca-glow shadow-[0_0_10px_rgba(255,214,0,0.3)]' : 
                'bg-gradient-to-r from-bio-cyan to-blue-500 shadow-[0_0_10px_rgba(0,255,242,0.3)]'
              }`}
              style={{ width: `${usedPercent}%` }}
            />
          </div>
          
          <div className="flex justify-between items-end">
            <div>
              <p className="text-xs uppercase tracking-wider text-text-muted mb-1">Created</p>
              <p className="text-sm">{project.created_at ? new Date(project.created_at).toLocaleDateString() : 'Unknown'}</p>
            </div>
          </div>

          <div className="pt-4 border-t border-trench-border/50 flex gap-4">
            <Link 
              to="/pointers" 
              search={{ project_id: project.id ? [project.id] : undefined }}
              className="flex items-center gap-1 text-xs text-bio-cyan hover:underline font-medium"
            >
              <HardDrive size={14} />
              View Pointers
            </Link>
            <div className="flex items-center gap-1 text-xs text-text-muted ml-auto">
              <ShieldCheck size={14} className="text-bio-cyan" />
              Active
            </div>
          </div>
        </div>
      ) : (
        <div className="animate-in fade-in slide-in-from-top-2 duration-300">
          <div className="mb-4 flex items-center justify-between">
            <h4 className="text-xs uppercase tracking-widest text-bio-cyan font-bold">Project Members</h4>
            <button 
              onClick={() => setShowMembers(false)}
              className="text-[10px] text-text-muted hover:text-text-primary uppercase"
            >
              Close
            </button>
          </div>
          <Members projectId={project.id || ''} />
        </div>
      )}
    </div>
  )
}
