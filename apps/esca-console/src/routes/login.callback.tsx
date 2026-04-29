import { createFileRoute, useNavigate } from '@tanstack/react-router'
import { useEffect } from 'react'
import { useAuth } from '../hooks/useAuth'
import { z } from 'zod'

const searchSchema = z.object({
  token: z.string().optional(),
})

export const Route = createFileRoute('/login/callback')({
  validateSearch: (search) => searchSchema.parse(search),
  component: LoginCallback,
})

function LoginCallback() {
  const { token } = Route.useSearch()
  const { login } = useAuth()
  const navigate = useNavigate()

  useEffect(() => {
    if (token) {
      login(token)
      navigate({ to: '/dashboard' })
    } else {
      navigate({ to: '/login' })
    }
  }, [token, login, navigate])

  return (
    <div className="min-h-screen bg-abyss-900 flex items-center justify-center">
      <div className="w-12 h-12 border-4 border-bio-cyan border-t-transparent rounded-full animate-spin"></div>
    </div>
  )
}
