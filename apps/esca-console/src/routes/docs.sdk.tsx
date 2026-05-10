import { createFileRoute } from '@tanstack/react-router'
import { MarkdownViewer } from '../components/MarkdownViewer'

// Import markdown content as string using Vite's ?raw query
import sdkDoc from '../assets/docs/sdk.md?raw'

export const Route = createFileRoute('/docs/sdk')({
  component: SdkDocs,
})

function SdkDocs() {
  return (
    <div className="max-w-4xl mx-auto pb-12">
      <MarkdownViewer content={sdkDoc} />
    </div>
  )
}
