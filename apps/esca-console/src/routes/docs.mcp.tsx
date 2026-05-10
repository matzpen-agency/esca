import { createFileRoute } from '@tanstack/react-router'
import { MarkdownViewer } from '../components/MarkdownViewer'

// Import markdown content as string using Vite's ?raw query
import mcpDoc from '../assets/docs/mcp.md?raw'

export const Route = createFileRoute('/docs/mcp')({
  component: McpDocs,
})

function McpDocs() {
  return (
    <div className="max-w-4xl mx-auto pb-12">
      <MarkdownViewer content={mcpDoc} />
    </div>
  )
}
