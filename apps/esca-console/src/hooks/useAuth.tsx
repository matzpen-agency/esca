import { useState, useEffect, createContext, useContext } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { setAuthToken } from '../api/client'
import type { User } from '../api/types'

interface AuthContextType {
  user: User | null
  token: string | null
  login: (token: string) => void
  logout: () => void
  isLoading: boolean
}

const AuthContext = createContext<AuthContextType | undefined>(undefined)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(localStorage.getItem('esca_token'))
  const queryClient = useQueryClient()

  useEffect(() => {
    if (token) {
      localStorage.setItem('esca_token', token)
      setAuthToken(token)
    } else {
      localStorage.removeItem('esca_token')
    }
  }, [token])

  const { data: user, isLoading } = useQuery<User>({
    queryKey: ['me'],
    queryFn: async () => {
      if (!token) return null
      const res = await fetch('/api/users/me', {
        headers: {
          Authorization: `Bearer ${token}`
        }
      })
      if (!res.ok) {
        if (res.status === 401) {
          logout()
          throw new Error('Unauthorized')
        }
        throw new Error('Failed to fetch user')
      }
      return res.json()
    },
    enabled: !!token,
    retry: false
  })

  const login = (newToken: string) => {
    localStorage.setItem('esca_token', newToken)
    setAuthToken(newToken)
    setToken(newToken)
  }

  const logout = () => {
    setToken(null)
    localStorage.removeItem('esca_token')
    queryClient.setQueryData(['me'], null)
    queryClient.invalidateQueries()
    window.location.href = '/'
  }

  return (
    <AuthContext.Provider value={{ user: user || null, token, login, logout, isLoading }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider')
  }
  return context
}
