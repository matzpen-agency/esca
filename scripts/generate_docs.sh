#!/bin/sh
set -e

echo "Generating Python SDK and MCP documentation..."

# Ensure we are at project root
cd "$(dirname "$0")/.."

# Create the target directory if it doesn't exist
mkdir -p apps/esca-console/src/assets/docs

if ! command -v python3 >/dev/null 2>&1; then
    echo "Warning: python3 is not installed. Skipping Python documentation generation."
    exit 0
fi

# Using system python to run the custom documentation generator (zero-dependency AST parser)
echo "Generating documentation using scripts/generate_docs.py..."
python3 scripts/generate_docs.py

echo "Documentation generated successfully!"
