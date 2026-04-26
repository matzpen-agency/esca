# Esca Console 🐙

The Esca Console is a modern, high-performance web dashboard for managing your Esca projects, monitoring storage stats, and managing API keys. It features a "Deep Ocean" aesthetic and a highly responsive user interface.

## ✨ Features

- **Dashboard Overview**: Real-time statistics on total projects, API keys, and system health.
- **Project Management**: Create and manage projects for isolating different data environments.
- **API Key Control**: Generate, view, and revoke API keys for secure access to the Broker.
- **Interactive UI**: Custom "Deep Ocean" theme with smooth transitions and interactive elements.

## 🛠️ Tech Stack

- **Framework**: [React](https://react.dev/) + [Vite](https://vitejs.dev/)
- **State Management**: [TanStack Query](https://tanstack.com/query/latest)
- **Routing**: [TanStack Router](https://tanstack.com/router/latest)
- **Styling**: Tailwind CSS
- **Icons**: [Lucide React](https://lucide.dev/)

## 🚀 Getting Started

### Prerequisites
- [Node.js](https://nodejs.org/) (v18+)
- [npm](https://www.npmjs.com/) or [pnpm](https://pnpm.io/)

### Local Development
1. Install dependencies:
   ```bash
   npm install
   ```
2. Start the development server:
   ```bash
   npm run dev
   ```
3. Open [http://localhost:5173](http://localhost:5173) in your browser.

## 🐳 Docker
The console is served using Nginx in production environments:
```bash
docker build -t esca-console -f apps/esca-console/Dockerfile .
```
