import { createFileRoute } from '@tanstack/react-router'
import SwaggerUI from 'swagger-ui-react'
import 'swagger-ui-react/swagger-ui.css'
import { useEffect, useState } from 'react'

export const Route = createFileRoute('/docs/api')({
  component: ApiDocs,
})

function ApiDocs() {
  const [mergedSpec, setMergedSpec] = useState<any>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    async function fetchAndMerge() {
      try {
        const [brokerRes, computeRes] = await Promise.all([
          fetch('/api/openapi.json'),
          fetch('/api/compute-openapi.json')
        ])
        
        if (!brokerRes.ok) throw new Error(`Broker API unavailable: ${brokerRes.statusText}`)
        if (!computeRes.ok) throw new Error(`Compute API unavailable: ${computeRes.statusText}`)

        const broker = await brokerRes.json()
        const compute = await computeRes.json()
        
        const merged = {
          ...broker,
          info: {
            ...broker.info,
            title: "Esca API Reference",
            version: broker.info.version,
            description: "Unified API documentation for Esca storage and execution services."
          },
          paths: {
            ...broker.paths,
            ...compute.paths
          },
          components: {
            ...broker.components,
            schemas: {
              ...broker.components?.schemas,
              ...compute.components?.schemas
            },
            securitySchemes: {
              ...broker.components?.securitySchemes,
              ...compute.components?.securitySchemes
            }
          }
        }
        setMergedSpec(merged)
      } catch (err: any) {
        console.error("Failed to merge API specs:", err)
        setError(err.message)
      }
    }
    fetchAndMerge()
  }, [])

  // Add dark mode styling for Swagger UI
  useEffect(() => {
    const style = document.createElement('style')
    style.innerHTML = `
      .swagger-ui {
        font-family: 'Inter', sans-serif !important;
        color: #ffffff !important;
        background: transparent !important;
        height: auto !important;
        overflow: visible !important;
      }
      .swagger-ui .wrapper {
        padding: 0 !important;
        max-width: none !important;
      }
      .swagger-ui .info .title, 
      .swagger-ui .info p, 
      .swagger-ui .info li,
      .swagger-ui .info .url,
      .swagger-ui .opblock-tag,
      .swagger-ui .opblock-summary-path,
      .swagger-ui .opblock-summary-description,
      .swagger-ui .opblock-description-wrapper p,
      .swagger-ui .opblock-section-header h4,
      .swagger-ui .tabli button,
      .swagger-ui .response-col_status,
      .swagger-ui .response-col_links,
      .swagger-ui .parameter__name,
      .swagger-ui .parameter__type,
      .swagger-ui .parameter__in,
      .swagger-ui .parameter__extension,
      .swagger-ui label,
      .swagger-ui .model-title,
      .swagger-ui .model,
      .swagger-ui .prop-type,
      .swagger-ui .prop-format,
      .swagger-ui .markdown p,
      .swagger-ui .markdown code {
        color: #ffffff !important;
      }
      .swagger-ui .opblock-summary-description,
      .swagger-ui .opblock-description-wrapper p,
      .swagger-ui .parameter__in,
      .swagger-ui .parameter__type,
      .swagger-ui .prop-type {
        color: #d1d5db !important;
        opacity: 0.9;
      }
      .swagger-ui .info .title span {
        background: #1f2937 !important;
        color: #22d3ee !important;
      }
      .swagger-ui .opblock {
        background: rgba(31, 41, 55, 0.4) !important;
        border-color: #374151 !important;
        box-shadow: none !important;
      }
      .swagger-ui .opblock .opblock-summary {
        border-bottom-color: #374151 !important;
      }
      .swagger-ui .scheme-container {
        background: transparent !important;
        box-shadow: none !important;
        border-bottom: 1px solid #374151 !important;
        padding: 20px 0 !important;
      }
      .swagger-ui select, 
      .swagger-ui input, 
      .swagger-ui textarea {
        background: #0a0f1c !important;
        color: #ffffff !important;
        border-color: #374151 !important;
      }
      .swagger-ui .btn {
        background: #1f2937 !important;
        color: #ffffff !important;
        border-color: #374151 !important;
        box-shadow: none !important;
        transition: all 0.2s;
      }
      .swagger-ui .btn:hover {
        background: #374151 !important;
      }
      .swagger-ui .btn.execute {
        background-color: #22d3ee !important;
        color: #0a0f1c !important;
        border: none !important;
        font-weight: bold !important;
      }
      .swagger-ui .btn.try-out {
        background-color: #1f2937 !important;
        color: #22d3ee !important;
        border-color: #22d3ee !important;
      }
      .swagger-ui .btn.authorize {
        background: rgba(34, 211, 238, 0.1) !important;
        color: #22d3ee !important;
        border-color: rgba(34, 211, 238, 0.3) !important;
      }
      .swagger-ui .btn.authorize svg {
        fill: #22d3ee !important;
      }
      .swagger-ui .authorization__btn svg {
        fill: #ffffff !important;
      }
      .swagger-ui .opblock-summary-control svg,
      .swagger-ui .arrow {
        fill: #ffffff !important;
      }
      .swagger-ui .opblock-tag-section .arrow {
        fill: #ffffff !important;
      }
      .swagger-ui .expand-methods svg,
      .swagger-ui .expand-operation svg {
        fill: #ffffff !important;
      }
      .swagger-ui .opblock-tag {
        border-bottom-color: #374151 !important;
        padding-top: 20px !important;
      }
      .swagger-ui section.models {
        border-color: #374151 !important;
        margin-top: 40px !important;
      }
      .swagger-ui section.models .model-container {
        background: rgba(31, 41, 55, 0.4) !important;
        margin: 10px 0 !important;
      }
      .swagger-ui .model-box {
        background: transparent !important;
      }
      /* Aggressive icon color sweep */
      .swagger-ui svg, 
      .swagger-ui svg path {
        fill: #ffffff !important;
        stroke: #ffffff !important;
      }
      .swagger-ui .btn.authorize svg,
      .swagger-ui .btn.authorize svg path {
        fill: #22d3ee !important;
        stroke: #22d3ee !important;
      }
      .swagger-ui .topbar {
        display: none !important;
      }
    `
    document.head.appendChild(style)
    return () => {
      document.head.removeChild(style)
    }
  }, [])

  return (
    <div className="w-full rounded-xl bg-[#0a0f1c]/80 backdrop-blur-md border border-trench-border p-6 shadow-2xl mb-12 min-h-[600px] flex flex-col">
      {error ? (
        <div className="flex-1 flex flex-col items-center justify-center text-red-400 gap-4">
          <p className="text-xl font-bold">Failed to load API Documentation</p>
          <p className="text-sm bg-red-950/40 p-3 rounded border border-red-900/50">{error}</p>
        </div>
      ) : mergedSpec ? (
        <SwaggerUI spec={mergedSpec} />
      ) : (
        <div className="flex-1 flex flex-col items-center justify-center gap-4">
          <div className="w-12 h-12 border-4 border-bio-cyan/20 border-t-bio-cyan rounded-full animate-spin"></div>
          <p className="text-bio-cyan font-medium animate-pulse">Assembling unified API reference...</p>
        </div>
      )}
    </div>
  )
}
