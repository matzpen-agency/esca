import { useCallback } from 'react'

/**
 * Hook that provides a utility for formatting byte sizes into human-readable strings.
 */
export function useFormatBytes() {
  const formatBytes = useCallback((bytes: number | string | undefined | null) => {
    const b = typeof bytes === 'string' ? parseInt(bytes, 10) : bytes
    if (b === 0 || !b || isNaN(b)) return '0 B'
    const k = 1024
    const sizes = ['B', 'KB', 'MB', 'GB', 'TB', 'PB']
    const i = Math.floor(Math.log(b) / Math.log(k))
    return parseFloat((b / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i]
  }, [])

  return { formatBytes }
}
