/**
 * Formats a date string into a relative "time ago" string (e.g., "5m ago", "2h ago").
 * Automatically handles UTC normalization if the 'Z' suffix is missing.
 */
export function formatTimeAgo(dateString?: string) {
  if (!dateString) return ''
  const now = new Date()
  
  // Ensure the date string is interpreted as UTC by appending 'Z' if missing
  const normalizedDate = (dateString.includes('Z') || dateString.includes('+')) 
    ? dateString 
    : `${dateString}Z`
    
  const date = new Date(normalizedDate)
  const seconds = Math.floor((now.getTime() - date.getTime()) / 1000)
  
  if (seconds < 60) return 'just now'
  
  const minutes = Math.floor(seconds / 60)
  if (minutes < 60) return `${minutes}m ago`
  
  const hours = Math.floor(minutes / 60)
  if (hours < 24) return `${hours}h ago`
  
  const days = Math.floor(hours / 24)
  if (days < 30) return `${days}d ago`
  
  return date.toLocaleDateString()
}
