import { createFileRoute, useSearch, useNavigate } from '@tanstack/react-router'
import { Database, Download, Trash2, Clock, HardDrive } from 'lucide-react'
import { usePointers, useDeletePointer, getDownloadUrl, useProjects } from '../api/queries'
import { ProjectMultiSelect } from '../components/ProjectMultiSelect'
import { useMemo } from 'react'
import { useFormatBytes } from '../hooks/useFormatBytes'
import { z } from 'zod'
import { formatTimeAgo } from '../utils/date'

const pointersSearchSchema = z.object({
  project_id: z.union([z.string(), z.array(z.string())]).optional().transform((val) => {
    if (!val) return undefined
    return Array.isArray(val) ? val : [val]
  }),
})

export const Route = createFileRoute('/pointers')({
  validateSearch: (search) => pointersSearchSchema.parse(search),
  component: PointersPage,
})

import type { Project } from '../api/types'

function PointersPage() {
  const search = useSearch({ from: '/pointers' })
  const navigate = useNavigate({ from: '/pointers' })
  const selectedProjectIds = useMemo(() => search.project_id || [], [search.project_id])
  
  const { data: pointers = [], isLoading } = usePointers(selectedProjectIds.length > 0 ? selectedProjectIds : undefined)
  const { data: projects = [] } = useProjects()
  const deletePointer = useDeletePointer()
  
  const handleProjectChange = (ids: string[]) => {
    navigate({
      search: (prev) => ({
        ...prev,
        project_id: ids.length > 0 ? ids : undefined,
      }),
    })
  }

  const { formatBytes } = useFormatBytes()

  const handleDelete = async (id: string, projectId: string) => {
    const project = projects.find((p: Project) => p.id === projectId)
    if (project?.role === 'guest') {
      alert("Guests do not have permission to delete pointers.")
      return
    }
    if (!confirm('Are you sure you want to delete this pointer? This will also remove the physical data from storage.')) return
    deletePointer.mutate(id)
  }

  const getProjectName = (id: string) => {
    return projects.find((p: Project) => p.id === id)?.name || id
  }

  const getTierColor = (tier: string) => {
    switch (tier) {
      case 'redis': return 'text-esca-glow border-esca-glow/30 bg-esca-glow/5'
      case 'mongo': return 'text-bio-cyan border-bio-cyan/30 bg-bio-cyan/5'
      case 's3': return 'text-text-primary border-trench-border bg-abyss-900'
      default: return 'text-text-muted border-trench-border bg-abyss-900'
    }
  }

  return (
    <div className="space-y-8 animate-in fade-in duration-500">
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div className="flex flex-col gap-1">
          <h2 className="text-3xl font-bold tracking-tight">Data Pointers</h2>
          <p className="text-text-muted">Manage reference IDs and their associated payloads.</p>
        </div>
        
        <div className="flex items-center gap-3">
          <ProjectMultiSelect 
            projects={projects} 
            selectedIds={selectedProjectIds} 
            onChange={handleProjectChange} 
          />
        </div>
      </div>

      <div className="bg-abyss-800 border border-trench-border rounded-lg overflow-hidden">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-trench-border bg-abyss-900/50">
              <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Pointer ID</th>
              <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Project</th>
              <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Tier</th>
              <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Size</th>
              <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold">Created</th>
              <th className="px-6 py-4 text-xs uppercase tracking-wider text-text-muted font-semibold text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-trench-border/50">
            {isLoading ? (
              <tr>
                <td colSpan={6} className="px-6 py-20 text-center">
                  <div className="w-8 h-8 border-2 border-bio-cyan border-t-transparent rounded-full animate-spin mx-auto"></div>
                </td>
              </tr>
            ) : pointers.length === 0 ? (
              <tr>
                <td colSpan={6} className="px-6 py-20 text-center text-text-muted">
                  <Database className="mx-auto mb-4 opacity-20" size={48} />
                  No pointers found.
                </td>
              </tr>
            ) : (
              pointers
                .map((pointer) => (
                  <tr key={pointer.esca_id} className="hover:bg-abyss-700/30 transition-colors group">
                    <td className="px-6 py-4">
                      <div className="flex items-center gap-2">
                        <HardDrive size={16} className="text-bio-cyan opacity-60" />
                        <span className="font-mono text-sm text-text-primary">{pointer.esca_id}</span>
                      </div>
                    </td>
                    <td className="px-6 py-4">
                      <span className="text-sm text-text-muted group-hover:text-text-primary transition-colors">
                        {getProjectName(pointer.project_id)}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <span className={`text-[10px] uppercase tracking-widest font-bold px-2 py-0.5 rounded border ${getTierColor(pointer.tier)}`}>
                        {pointer.tier}
                      </span>
                    </td>
                    <td className="px-6 py-4">
                      <span className="text-sm font-mono text-text-primary">
                        {formatBytes(pointer.size_bytes)}
                      </span>
                    </td>
                    <td className="px-6 py-4 text-sm text-text-muted">
                      <div className="flex items-center gap-1.5">
                        <Clock size={14} />
                        {pointer.created_at ? formatTimeAgo(pointer.created_at) : 'Unknown'}
                      </div>
                    </td>
                    <td className="px-6 py-4 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <a 
                          href={pointer.esca_id && getDownloadUrl(pointer.esca_id)}
                          download
                          className="p-2 text-text-muted hover:text-bio-cyan hover:bg-abyss-700 rounded-md transition-all"
                          title="Download Payload"
                        >
                          <Download size={16} />
                        </a>
                        {projects.length > 0 && projects.find((p: Project) => p.id === pointer.project_id)?.role !== 'guest' && (
                          <button 
                            onClick={() => pointer.esca_id && handleDelete(pointer.esca_id, pointer.project_id)}
                            className="p-2 text-text-muted hover:text-esca-glow hover:bg-abyss-700 rounded-md transition-all"
                            title="Delete Pointer"
                            disabled={!pointer.esca_id}
                          >
                            <Trash2 size={16} />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
