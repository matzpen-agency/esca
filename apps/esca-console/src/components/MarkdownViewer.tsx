import ReactMarkdown from 'react-markdown'
import rehypeHighlight from 'rehype-highlight'
import 'highlight.js/styles/github-dark.css'

export function MarkdownViewer({ content }: { content: string }) {
  return (
    <div className="markdown-body px-4 py-8">
      <style>{`
        .markdown-body {
          color: #e5e7eb;
          line-height: 1.6;
          font-size: 1rem;
        }
        .markdown-body h1 {
          font-size: 2.5rem;
          font-weight: 800;
          margin-bottom: 2rem;
          color: #ffffff;
          border-bottom: 1px solid rgba(255, 255, 255, 0.1);
          padding-bottom: 0.75rem;
          letter-spacing: -0.025em;
        }
        .markdown-body h2 {
          font-size: 1.875rem;
          font-weight: 700;
          margin-top: 3rem;
          margin-bottom: 1.25rem;
          color: #ffffff;
          display: flex;
          align-items: center;
          gap: 0.5rem;
        }
        .markdown-body h3 {
          font-size: 1.25rem;
          font-weight: 600;
          margin-top: 2.5rem;
          margin-bottom: 1rem;
          color: #22d3ee;
          background: rgba(34, 211, 238, 0.05);
          padding: 0.5rem 1rem;
          border-radius: 0.5rem;
          border-left: 4px solid #22d3ee;
        }
        .markdown-body p {
          margin-bottom: 1.25rem;
          color: #9ca3af;
        }
        .markdown-body strong {
          color: #ffffff;
          font-weight: 600;
        }
        .markdown-body a {
          color: #22d3ee;
          text-decoration: underline;
          text-underline-offset: 4px;
        }
        .markdown-body ul, .markdown-body ol {
          margin-bottom: 1.5rem;
          padding-left: 1.5rem;
        }
        .markdown-body li {
          margin-bottom: 0.5rem;
          color: #9ca3af;
        }
        .markdown-body pre {
          background-color: #0d1117 !important;
          padding: 1.25rem;
          border-radius: 0.75rem;
          margin: 1.5rem 0;
          border: 1px solid rgba(255, 255, 255, 0.1);
          box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06);
        }
        .markdown-body code {
          font-family: 'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
          font-size: 0.9em;
        }
        .markdown-body :not(pre) > code {
          background-color: rgba(255, 255, 255, 0.1);
          color: #22d3ee;
          padding: 0.2rem 0.4rem;
          border-radius: 0.375rem;
        }
        .markdown-body blockquote {
          border-left: 4px solid #374151;
          padding-left: 1.25rem;
          margin: 1.5rem 0;
          color: #6b7280;
          font-style: italic;
        }
        .markdown-body table {
          width: 100%;
          border-collapse: collapse;
          margin: 2rem 0;
          font-size: 0.9375rem;
        }
        .markdown-body th {
          background-color: rgba(31, 41, 55, 0.5);
          color: #ffffff;
          font-weight: 600;
          text-align: left;
          padding: 0.75rem 1rem;
          border: 1px solid rgba(255, 255, 255, 0.1);
        }
        .markdown-body td {
          padding: 0.75rem 1rem;
          border: 1px solid rgba(255, 255, 255, 0.1);
          color: #9ca3af;
        }
        .markdown-body tr:nth-child(even) {
          background-color: rgba(255, 255, 255, 0.02);
        }
      `}</style>
      <ReactMarkdown rehypePlugins={[rehypeHighlight]}>
        {content}
      </ReactMarkdown>
    </div>
  )
}
