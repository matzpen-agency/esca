import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Trash2, User as UserIcon, Loader2, Mail } from 'lucide-react'
import { useAuth } from '../hooks/useAuth'
import type { Member } from '../api/types'

export function Members({ projectId }: { projectId: string }) {
  const { token, user: currentUser } = useAuth()
  const queryClient = useQueryClient()
  const [newEmail, setNewEmail] = useState('')
  const [newRole, setNewRole] = useState<'manager' | 'developer' | 'guest'>('developer')

  const { data: members, isLoading } = useQuery<Member[]>({
    queryKey: ['project', projectId, 'members'],
    queryFn: async () => {
      const res = await fetch(`/api/users/projects/${projectId}/members`, {
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) throw new Error('Failed to fetch members')
      return res.json()
    }
  })

  const addMemberMutation = useMutation({
    mutationFn: async ({ email, role }: { email: string, role: Member['role'] }) => {
      const res = await fetch(`/api/users/projects/${projectId}/members?email=${email}&role=${role}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) {
        const error = await res.json()
        throw new Error(error.detail || 'Failed to add member')
      }
      return res.json()
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project', projectId, 'members'] })
      setNewEmail('')
    }
  })

  const removeMemberMutation = useMutation({
    mutationFn: async (userId: string) => {
      const res = await fetch(`/api/users/projects/${projectId}/members/${userId}`, {
        method: 'DELETE',
        headers: { Authorization: `Bearer ${token}` }
      })
      if (!res.ok) throw new Error('Failed to remove member')
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['project', projectId, 'members'] })
    }
  })

  if (isLoading) {
    return <div className="flex justify-center p-8"><Loader2 className="animate-spin text-bio-cyan" /></div>
  }

  const userMember = members?.find(m => m.user_id === currentUser?.id)
  const isManager = userMember?.role === 'manager' || currentUser?.is_admin

  return (
    <div className="space-y-6">
      {isManager && (
        <div className="bg-abyss-900/50 p-4 rounded-lg border border-trench-border">
          <div className="flex flex-col gap-3">
            <div className="relative">
              <Mail className="absolute left-3 top-1/2 -translate-y-1/2 text-text-muted" size={14} />
              <input
                type="email"
                placeholder="user@example.com"
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
                className="w-full bg-abyss-800 border border-trench-border rounded-md py-1.5 pl-9 pr-4 text-sm focus:ring-1 focus:ring-bio-cyan outline-none transition-all"
              />
            </div>
            <div className="flex gap-2">
              <select
                value={newRole}
                onChange={(e) => setNewRole(e.target.value as Member['role'])}
                className="flex-1 bg-abyss-800 border border-trench-border rounded-md px-3 py-1.5 text-sm outline-none focus:ring-1 focus:ring-bio-cyan"
              >
                <option value="guest">Guest</option>
                <option value="developer">Developer</option>
                <option value="manager">Manager</option>
              </select>
              <button
                onClick={() => addMemberMutation.mutate({ email: newEmail, role: newRole })}
                disabled={addMemberMutation.isPending || !newEmail}
                className="bg-bio-cyan text-abyss-900 px-4 py-1.5 rounded-md font-bold text-sm hover:scale-105 transition-all disabled:opacity-50 disabled:scale-100"
              >
                {addMemberMutation.isPending ? '...' : 'Add'}
              </button>
            </div>
          </div>
          {addMemberMutation.error && (
            <p className="text-red-400 text-[10px] mt-2">{addMemberMutation.error.message}</p>
          )}
        </div>
      )}

      <div className="max-h-[300px] overflow-y-auto pr-2 custom-scrollbar">
        <div className="space-y-2">
          {members?.map((member) => (
            <div key={member.user_id} className="flex items-center justify-between p-3 rounded-md bg-abyss-900/30 border border-trench-border/30 hover:border-bio-cyan/20 transition-all group">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-abyss-700 flex items-center justify-center border border-trench-border shrink-0">
                  <UserIcon size={14} className="text-text-muted" />
                </div>
                <div className="min-w-0">
                  <div className="text-sm font-medium truncate">{member.full_name || member.email}</div>
                  <div className="flex items-center gap-2">
                    <span className={`text-[9px] font-bold uppercase tracking-widest ${
                      member.role === 'manager' ? 'text-esca-glow' :
                      member.role === 'developer' ? 'text-bio-cyan' :
                      'text-text-muted'
                    }`}>
                      {member.role}
                    </span>
                  </div>
                </div>
              </div>
              
              {isManager && member.user_id !== currentUser?.id && (
                <button
                  onClick={() => removeMemberMutation.mutate(member.user_id)}
                  className="p-1.5 text-text-muted hover:text-red-400 hover:bg-red-500/10 rounded transition-all opacity-0 group-hover:opacity-100"
                  title="Remove"
                >
                  <Trash2 size={14} />
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  )
}
