import { cn } from '../utils/cn'

interface LogoProps {
  className?: string
  size?: 'sm' | 'md' | 'lg' | 'xl'
  withText?: boolean
}

export function Logo({ className, size = 'md', withText = true }: LogoProps) {
  const sizeClasses = {
    sm: 'w-8 h-8',
    md: 'w-10 h-10',
    lg: 'w-14 h-14',
    xl: 'w-24 h-24'
  }

  const textClasses = {
    sm: 'text-lg',
    md: 'text-xl',
    lg: 'text-2xl',
    xl: 'text-4xl'
  }

  return (
    <div className={cn("flex items-center gap-3", className)}>
      <div className={cn(
        "bg-abyss-800 rounded-lg overflow-hidden shadow-2xl transition-all duration-500 relative group hover:shadow-[0_0_30px_rgba(253,224,71,0.3)] hover:scale-105",
        sizeClasses[size]
      )}>

        <img 
          src="/logo.png" 
          alt="Esca Logo" 
          className="w-full h-full object-cover relative z-10 p-0.5"
        />
      </div>
      
      {withText && (
        <h1 className={cn(
          "font-black tracking-tighter bg-gradient-to-r from-esca-glow to-bio-cyan bg-clip-text text-transparent",
          textClasses[size]
        )}>
          ESCA
        </h1>
      )}
    </div>
  )
}
