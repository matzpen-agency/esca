import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { client, API_URL } from './client'
import { useAuth } from '../hooks/useAuth'
import type { Project } from './types'

// --- Projects ---

export function useProjects() {
  return useQuery({
    queryKey: ['projects'],
    queryFn: async () => {
      const { data, error } = await client.GET('/mgmt/projects', {})
      if (error) throw error
      return data as Project[]
    },
  })
}

export function useCreateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (body: { name: string; quota_bytes: number; retention_hours: number | null }) => {
      const { data, error } = await client.POST('/mgmt/projects', {
        body,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

export function useUpdateProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, ...body }: { id: string; name?: string; quota_bytes?: number; retention_hours?: number | null }) => {
      const { data, error } = await client.PATCH('/mgmt/projects/{project_id}', {
        params: { path: { project_id: id } },
        body,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

export function useCleanup() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      const { data, error } = await client.POST('/mgmt/cleanup', {})
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pointers'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}


export function useDeleteProject() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => {
      const { error } = await client.DELETE('/mgmt/projects/{project_id}', {
        params: { path: { project_id: id } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['projects'] })
      queryClient.invalidateQueries({ queryKey: ['keys'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

// --- API Keys ---

export function useApiKeys(projectId?: string) {
  return useQuery({
    queryKey: ['keys', projectId],
    queryFn: async () => {
      const { data, error } = await client.GET('/mgmt/keys', {
        params: { query: { project_id: projectId } },
      })
      if (error) throw error
      return data
    },
  })
}

export function useCreateApiKey() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (body: { project_id: string; label: string }) => {
      const { data, error } = await client.POST('/mgmt/keys', {
        body,
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['keys'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

export function useDeleteApiKey() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => {
      const { error } = await client.DELETE('/mgmt/keys/{key_id}', {
        params: { path: { key_id: id } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['keys'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

// --- Stats ---

export function useStats() {
  const { user } = useAuth()
  return useQuery({
    queryKey: ['stats'],
    queryFn: async () => {
      const { data, error } = await client.GET('/mgmt/stats', {})
      if (error) throw error
      return data
    },
    enabled: !!user,
  })
}

export function useHealth() {
  const { user } = useAuth()
  return useQuery({
    queryKey: ['health'],
    queryFn: async () => {
      const { data, error } = await client.GET('/mgmt/health', {})
      if (error) throw error
      return data
    },
    refetchInterval: 10000, // Refresh every 10 seconds
    enabled: !!user && user.is_admin,
  })
}
// --- Pointers ---

export function usePointers(projectIds?: string[], limit?: number) {
  return useQuery({
    queryKey: ['pointers', projectIds, limit],
    queryFn: async () => {
      const { data, error } = await client.GET('/mgmt/pointers', {
        params: { query: { project_id: projectIds, limit } },
      })
      if (error) throw error
      return data
    },
  })
}

export function useDeletePointer() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (id: string) => {
      const { error } = await client.DELETE('/mgmt/pointers/{esca_id}', {
        params: { path: { esca_id: id } },
      })
      if (error) throw error
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pointers'] })
      queryClient.invalidateQueries({ queryKey: ['stats'] })
    },
  })
}

export function getDownloadUrl(escaId: string) {
  const token = localStorage.getItem('esca_token')
  return `${API_URL}/mgmt/pointers/${escaId}/download?token=${token}`
}

// --- Users ---

export function useUsers() {
  const { user } = useAuth()
  return useQuery({
    queryKey: ['users'],
    queryFn: async () => {
      const { data, error } = await client.GET('/users/users', {})
      if (error) throw error
      return data
    },
    enabled: !!user && user.is_admin,
  })
}

export function useUpdateUser() {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async ({ id, is_admin }: { id: string; is_admin: boolean }) => {
      const { data, error } = await client.PATCH('/users/{user_id}' as any, {
        params: { path: { user_id: id } },
        body: { is_admin },
      })
      if (error) throw error
      return data
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['users'] })
    },
  })
}

export function useAuthConfig() {
  return useQuery({
    queryKey: ['auth-config'],
    queryFn: async () => {
      const response = await fetch(`${API_URL}/auth/config`)
      if (!response.ok) throw new Error('Failed to fetch auth config')
      return response.json() as Promise<{ methods: { id: string; name: string; icon: string }[] }>
    },
  })
}
