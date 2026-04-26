import { useState, useRef, useEffect } from 'react'
import { Search, ChevronDown, X, Check } from 'lucide-react'

import type { components } from '../api/schema'

type Project = components['schemas']['Project']

interface ProjectMultiSelectProps {
  projects: Project[]
  selectedIds: string[]
  onChange: (ids: string[]) => void
}

export function ProjectMultiSelect({ projects, selectedIds, onChange }: ProjectMultiSelectProps) {
  const [isOpen, setIsOpen] = useState(false)
  const [searchTerm, setSearchTerm] = useState('')
  const dropdownRef = useRef<HTMLDivElement>(null)

  const filteredProjects = projects.filter(p => 
    p.name.toLowerCase().includes(searchTerm.toLowerCase())
  )

  const toggleProject = (id: string) => {
    if (selectedIds.includes(id)) {
      onChange(selectedIds.filter(i => i !== id))
    } else {
      onChange([...selectedIds, id])
    }
  }

  const removeProject = (id: string, e: React.MouseEvent) => {
    e.stopPropagation()
    onChange(selectedIds.filter(i => i !== id))
  }

  const clearAll = (e: React.MouseEvent) => {
    e.stopPropagation()
    onChange([])
  }

  useEffect(() => {
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setIsOpen(false)
      }
    }
    document.addEventListener('mousedown', handleClickOutside)
    return () => document.removeEventListener('mousedown', handleClickOutside)
  }, [])

  return (
    <div className="relative w-full md:w-80" ref={dropdownRef}>
      <div 
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center justify-between gap-2 px-3 py-2 bg-abyss-800 border border-trench-border rounded-md cursor-pointer hover:border-bio-cyan/50 transition-all min-h-[42px]"
      >
        <div className="flex flex-wrap gap-1 items-center flex-1 min-w-0">
          {selectedIds.length === 0 ? (
            <span className="text-text-muted text-sm px-1">Filter by projects...</span>
          ) : (
            <div className="flex flex-wrap gap-1 max-w-full">
              {selectedIds.length <= 2 ? (
                selectedIds.map(id => (
                  <span 
                    key={id} 
                    className="flex items-center gap-1 bg-bio-cyan/10 text-bio-cyan border border-bio-cyan/30 text-[10px] uppercase font-bold px-1.5 py-0.5 rounded"
                  >
                    {projects.find(p => p.id === id)?.name || id}
                    <X size={10} className="cursor-pointer hover:text-white" onClick={(e) => removeProject(id, e)} />
                  </span>
                ))
              ) : (
                <span className="text-bio-cyan text-sm font-semibold px-1">
                  {selectedIds.length} projects selected
                </span>
              )}
            </div>
          )}
        </div>
        
        <div className="flex items-center gap-1 text-text-muted">
          {selectedIds.length > 0 && (
            <X size={14} className="hover:text-text-primary" onClick={clearAll} />
          )}
          <ChevronDown size={18} className={`transition-transform ${isOpen ? 'rotate-180' : ''}`} />
        </div>
      </div>

      {isOpen && (
        <div className="absolute z-50 w-full mt-2 bg-abyss-800 border border-trench-border rounded-lg shadow-2xl overflow-hidden animate-in zoom-in-95 duration-200">
          <div className="p-2 border-b border-trench-border bg-abyss-900/50">
            <div className="relative">
              <Search size={14} className="absolute left-2.5 top-1/2 -translate-y-1/2 text-text-muted" />
              <input 
                type="text" 
                autoFocus
                placeholder="Search projects..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                className="w-full bg-abyss-900 border border-trench-border rounded p-1.5 pl-8 text-sm outline-none focus:border-bio-cyan transition-all"
              />
            </div>
          </div>
          
          <div className="max-h-60 overflow-y-auto p-1 custom-scrollbar">
            {filteredProjects.length === 0 ? (
              <div className="p-4 text-center text-text-muted text-sm">
                No projects found
              </div>
            ) : (
              filteredProjects.map(project => {
                const isSelected = project.id && selectedIds.includes(project.id)
                return (
                  <div 
                    key={project.id}
                    onClick={() => project.id && toggleProject(project.id)}
                    className={`flex items-center justify-between p-2 rounded cursor-pointer transition-colors ${
                      isSelected ? 'bg-bio-cyan/5 text-bio-cyan' : 'hover:bg-abyss-700 text-text-muted hover:text-text-primary'
                    }`}
                  >
                    <span className="text-sm truncate">{project.name}</span>
                    {isSelected && <Check size={14} />}
                  </div>
                )
              })
            )}
          </div>
          
          {selectedIds.length > 0 && (
            <div className="p-2 border-t border-trench-border bg-abyss-900/30 flex justify-between items-center">
              <span className="text-[10px] text-text-muted uppercase tracking-wider">{selectedIds.length} Selected</span>
              <button 
                onClick={clearAll}
                className="text-[10px] text-bio-cyan hover:underline uppercase font-bold"
              >
                Clear All
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
