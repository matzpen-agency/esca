import { createFileRoute } from '@tanstack/react-router'
import { Key, Plus, Trash2, Copy, Check, AlertCircle } from 'lucide-react'
import { useState, useEffect } from 'react'
import { useApiKeys, useProjects, useCreateApiKey, useDeleteApiKey } from '../api/queries'
import { ProjectMultiSelect } from '../components/ProjectMultiSelect'
import { useSearch, useNavigate } from '@tanstack/react-router'
import { z } from 'zod'
import { useMemo } from 'react'
import type { ApiKey, Project } from '../api/types'
import { formatTimeAgo } from '../utils/date'

const keysSearchSchema = z.object({
  project_id: z.union([z.string(), z.array(z.string())]).optional().transform((val) => {
    if (!val) return undefined
    return Array.isArray(val) ? val : [val]
  }),
})

export const Route = createFileRoute('/keys')({
  validateSearch: (search) => keysSearchSchema.parse(search),
  component: KeysPage,
})

function KeysPage() {
  const search = useSearch({ from: '/keys' })
  const navigate = useNavigate({ from: '/keys' })
  const selectedProjectIds = useMemo(() => search.project_id || [], [search.project_id])

  const { data: keys = [], isLoading: isKeysLoading } = useApiKeys(selectedProjectIds.length > 0 ? selectedProjectIds[0] : undefined)
  const { data: projects = [], isLoading: isProjectsLoading } = useProjects()
  const createKey = useCreateApiKey()
  const deleteKey = useDeleteApiKey()

  const [isCreating, setIsCreating] = useState(false)
  const [newKeyLabel, setNewKeyLabel] = useState('Default Key')
  const [selectedProjectId, setSelectedProjectId] = useState('')
  const [newlyCreatedKey, setNewlyCreatedKey] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  const isLoading = isKeysLoading || isProjectsLoading

  useEffect(() => {
    if (projects.length > 0 && !selectedProjectId && projects[0].id) {
      setSelectedProjectId(projects[0].id)
    }
  }, [projects, selectedProjectId])

  const handleCreateKey = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedProjectId) return
    
    createKey.mutate({ project_id: selectedProjectId, label: newKeyLabel }, {
      onSuccess: (data: any) => {
        setNewlyCreatedKey(data.raw_key)
        setNewKeyLabel('Default Key')
        setIsCreating(false)
      }
    })
  }

  const handleDeleteKey = async (id: string, projectId: string) => {
    const project = projects.find((p: Project) => p.id === projectId)
    if (project?.role === 'guest') {
      alert("Guests do not have permission to revoke API keys.")
      return
    }
    if (!confirm('Are you sure you want to revoke this API key? This action cannot be undone.')) return
    deleteKey.mutate(id)
  }

  const copyToClipboard = (text: string) => {
    navigator.clipboard.writeText(text)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="flex items-center justify-between">
        <div className="flex flex-col gap-1">
          <h2 className="text-3xl font-bold tracking-tight">API Keys</h2>
          <p className="text-text-muted">Manage authentication keys for your projects.</p>
        </div>
        <div className="flex items-center gap-3">
          <ProjectMultiSelect 
            projects={projects} 
            selectedIds={selectedProjectIds} 
            onChange={(ids) => navigate({ search: (prev) => ({ ...prev, project_id: ids.length > 0 ? ids : undefined }) })} 
          />
          <button 
            onClick={() => setIsCreating(true)}
            disabled={projects.length === 0 || projects.every((p: Project) => p.role === 'guest')}
            className="bg-esca-glow text-abyss-900 px-4 py-2 rounded-md font-semibold flex items-center gap-2 hover:opacity-90 transition-all glow-esca disabled:opacity-50 disabled:cursor-not-allowed h-[42px]"
          >
            <Plus size={18} /> New API Key
          </button>
        </div>
      </div>

      {newlyCreatedKey && (
        <div className="bg-bio-cyan/10 border border-bio-cyan/30 rounded-md p-6 animate-in zoom-in duration-300">
          <div className="flex items-center gap-2 text-bio-cyan mb-2">
            <AlertCircle size={18} />
            <h3 className="font-semibold">Key Created Successfully</h3>
          </div>
          <p className="text-sm text-text-muted mb-4">
            Copy this key now. For security reasons, we won't show it again.
          </p>
          <div className="flex gap-2">
            <div className="flex-1 bg-abyss-900 font-mono text-sm border border-trench-border rounded-md px-4 py-3 flex items-center justify-between">
              <span className="text-esca-glow break-all">{newlyCreatedKey}</span>
              <button 
                onClick={() => copyToClipboard(newlyCreatedKey)}
                className="text-text-muted hover:text-text-primary p-2"
              >
                {copied ? <Check size={18} className="text-bio-cyan" /> : <Copy size={18} />}
              </button>
            </div>
            <button 
              onClick={() => setNewlyCreatedKey(null)}
              className="bg-abyss-700 hover:bg-abyss-600 px-6 rounded-md text-sm font-medium transition-all"
            >
              Done
            </button>
          </div>
        </div>
      )}

      {isCreating && (
        <div className="bg-abyss-800 border border-esca-glow/30 rounded-md p-6 animate-in slide-in-from-top duration-300">
          <h3 className="text-lg font-semibold mb-4">Create New API Key</h3>
          <form onSubmit={handleCreateKey} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="space-y-2">
                <label className="text-xs uppercase tracking-wider text-text-muted">Project</label>
                <select 
                  value={selectedProjectId}
                  onChange={(e) => setSelectedProjectId(e.target.value)}
                  className="w-full bg-abyss-900 border border-trench-border rounded-md px-4 py-2 outline-none focus:border-esca-glow transition-all h-[42px]"
                >
                  {projects.filter((p: Project) => p.role !== 'guest').map((p: Project) => (
                    <option key={p.id} value={p.id}>{p.name}</option>
                  ))}
                </select>
              </div>
              <div className="space-y-2">
                <label className="text-xs uppercase tracking-wider text-text-muted">Label</label>
                <input 
                  type="text" 
                  placeholder="Key Label (e.g. Frontend App)" 
                  value={newKeyLabel}
                  onChange={(e) => setNewKeyLabel(e.target.value)}
                  className="w-full bg-abyss-900 border border-trench-border rounded-md px-4 py-2 outline-none focus:border-esca-glow transition-all"
                  disabled={createKey.isPending}
                />
              </div>
            </div>
            <div className="flex gap-4 pt-2">
              <button 
                type="submit"
                disabled={createKey.isPending}
                className="bg-bio-cyan text-abyss-900 px-6 py-2 rounded-md font-semibold hover:opacity-90 transition-all disabled:opacity-50"
              >
                {createKey.isPending ? 'Generating...' : 'Generate Key'}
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
        <div className="bg-abyss-800 border border-trench-border rounded-md overflow-hidden">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-trench-border bg-abyss-900/50">
                <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Label</th>
                <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Project</th>
                <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Status</th>
                <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Created</th>
                <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-trench-border/50">
              {keys.length === 0 ? (
                <tr>
                  <td colSpan={5} className="px-6 py-12 text-center text-text-muted">
                    No API keys found. {projects.length === 0 ? 'Create a project first.' : 'Create one to start using the API.'}
                  </td>
                </tr>
              ) : (
                keys
                  .filter((key: ApiKey) => selectedProjectIds.length === 0 || selectedProjectIds.includes(key.project_id))
                  .map((key: ApiKey) => (
                    <KeyRow 
                      key={key.id} 
                      apiKey={key} 
                      projectName={projects.find((p: Project) => p.id === key.project_id)?.name || 'Unknown'} 
                      role={projects.find((p: Project) => p.id === key.project_id)?.role || 'manager'}
                      onDelete={() => key.id && handleDeleteKey(key.id, key.project_id)}
                    />
                  ))
              )}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

function KeyRow({ apiKey, projectName, role, onDelete }: { apiKey: ApiKey; projectName: string; role: string; onDelete: () => void }) {
  return (
    <tr className="hover:bg-abyss-700/30 transition-all group">
      <td className="px-6 py-4">
        <div className="flex items-center gap-3">
          <div className="text-esca-glow"><Key size={16} /></div>
          <span className="font-medium">{apiKey.label}</span>
        </div>
      </td>
      <td className="px-6 py-4 text-sm text-text-muted">{projectName}</td>
      <td className="px-6 py-4">
        <span className="flex items-center gap-1.5 text-xs text-bio-cyan">
          <span className="w-1.5 h-1.5 rounded-full bg-bio-cyan glow-bio"></span>
          Active
        </span>
      </td>
      <td className="px-6 py-4 text-sm text-text-muted">
        <span className="font-medium">
            {apiKey.created_at ? formatTimeAgo(apiKey.created_at) : 'Unknown'}
        </span>
      </td>
      <td className="px-6 py-4 text-right">
        {role !== 'guest' && (
          <button 
            onClick={onDelete}
            className="p-2 text-text-muted hover:text-esca-glow transition-all"
            title="Revoke Key"
          >
            <Trash2 size={16} />
          </button>
        )}
      </td>
    </tr>
  )
}
