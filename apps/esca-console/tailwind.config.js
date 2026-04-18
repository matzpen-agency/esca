/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        abyss: {
          900: '#0A0F1C',
          800: '#111827',
          700: '#1F2937',
        },
        esca: {
          glow: '#FDE047', 
        },
        bio: {
          cyan: '#22D3EE',
        },
        trench: {
          border: '#374151',
        }
      },
      fontFamily: {
        sans: ['Inter', 'sans-serif'],
        mono: ['JetBrains Mono', 'monospace'],
      },
    },
  },
  plugins: [],
}
