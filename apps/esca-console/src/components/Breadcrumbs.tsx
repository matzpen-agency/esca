import { useLocation, Link } from '@tanstack/react-router'
import { ChevronRight, Home } from 'lucide-react'

export function Breadcrumbs() {
  const location = useLocation()
  const pathnames = location.pathname.split('/').filter((x) => x)

  return (
    <nav className="flex items-center gap-2 text-sm font-medium">
      <Link
        to="/"
        className="text-text-muted hover:text-bio-cyan transition-colors flex items-center gap-1"
      >
        <Home size={14} />
        <span>Esca</span>
      </Link>

      {pathnames.map((value, index) => {
        const to = `/${pathnames.slice(0, index + 1).join('/')}`
        const isLast = index === pathnames.length - 1
        const label = value.charAt(0).toUpperCase() + value.slice(1).replace(/-/g, ' ')

        return (
          <div key={to} className="flex items-center gap-2">
            <ChevronRight size={14} className="text-text-muted/40" />
            {isLast ? (
              <span className="text-text-primary capitalize">{label}</span>
            ) : (
              <Link
                to={to}
                className="text-text-muted hover:text-bio-cyan transition-colors capitalize"
              >
                {label}
              </Link>
            )}
          </div>
        )
      })}
    </nav>
  )
}
