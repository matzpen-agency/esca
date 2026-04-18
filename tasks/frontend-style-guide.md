
# Esca UI/UX Style Guide

## 1. Core Aesthetic Philosophy

* **The Canvas (Deep Ocean):** The UI is inherently dark mode. Backgrounds are deep, desaturated abyssal blues—never pure black. This creates a sense of infinite depth and reduces eye strain for developers.
* **The Lure (Bioluminescence):** Color is used *strictly* for attention and interaction. Neon cyan and electric yellow pierce the darkness to highlight active states, primary buttons, and critical data points.
* **The Structure (Geometric/Modern):** Clean lines, sharp corners (or very subtle rounding), and high-contrast borders. The interface should feel like a precise navigational instrument operating in a hostile environment.

---

## 2. Color Palette (Tailwind Configuration)

Add these custom colors to your `tailwind.config.js` under `theme.extend.colors`.

### The Abyss (Backgrounds & Surfaces)

These form the layers of your application.

* **`abyss-900` (`#0A0F1C`):** The absolute background (The App Canvas).
* **`abyss-800` (`#111827`):** Base layer for Cards, Sidebars, and Panels.
* **`abyss-700` (`#1F2937`):** Elevated surfaces, dropdown menus, and hover states for dark rows.

### The Lure (Primary Accents)

Used for primary actions, active tabs, and positive data visualizations.

* **`esca-glow` (`#FDE047` / Yellow 300):** The literal "Lure." Use for the absolute most important call-to-action (e.g., "Generate API Key") and alert icons.
* **`bio-cyan` (`#22D3EE` / Cyan 400):** The secondary bioluminescence. Used for active navigation states, links, and secondary buttons.

### The Structure (Borders & Text)

* **`trench-border` (`#374151` / Gray 700):** A subtle, geometric outline for all cards and inputs to separate them from the abyss.
* **`text-primary` (`#F3F4F6` / Gray 100):** Crisp, high-contrast white for headings and primary data.
* **`text-muted` (`#9CA3AF` / Gray 400):** For secondary text, table headers, and inactive states.

---

## 3. Typography

Since Esca is a developer tool and data broker, typography must be highly legible and technical.

* **Primary Font (UI & Headings):** `Inter` or `Geist`. Clean, modern, and geometrically precise sans-serif.
* **Monospace Font (Data, Code, Pointers):** `JetBrains Mono` or `Fira Code`. Use this explicitly whenever displaying an `esca_id` (e.g., `esca-abcd-1234`), API keys, or JSON payloads.

---

## 4. UI Components & Geometry

### Cards & Containers (The "Glass & Steel" look)

Cards should not look like floating paper; they should look like reinforced viewing ports.

* **Tailwind Classes:** `bg-abyss-800 border border-trench-border rounded-md shadow-lg`.
* **Geometry:** Keep border radii small (`rounded-md` or `rounded-sm`). Avoid pill-shaped (`rounded-full`) elements except for small status dots or avatars.

### Buttons

* **Primary Action (The Lure):** `bg-esca-glow text-abyss-900 font-bold rounded-md hover:bg-yellow-300 transition-all hover:shadow-[0_0_15px_rgba(253,224,71,0.4)]`
  *(Notice the custom box-shadow to create the bioluminescent glow effect on hover).*
* **Secondary Action (Ghost/Outline):** `border border-bio-cyan text-bio-cyan rounded-md hover:bg-bio-cyan/10 transition-all`

### Inputs & Forms

* **Tailwind Classes:** `bg-abyss-900 border border-trench-border text-text-primary focus:border-bio-cyan focus:ring-1 focus:ring-bio-cyan rounded-md`.
* Forms should feel embedded in the surface, glowing slightly cyan when focused.

---

## 5. Effects & Animation

* **Bioluminescent Glow:** Use Tailwind's arbitrary values for `box-shadow` or `drop-shadow` to create glows rather than flat shadows.
  * *Example:* When a user copies an API key to their clipboard, flash a `drop-shadow-[0_0_8px_rgba(34,211,238,0.8)]` (cyan glow) on the success icon.
* **Fluid Transitions:** Water is fluid, so state changes should not be instantaneous. Apply `transition-all duration-200 ease-in-out` to all interactive elements (buttons, inputs, row hovers).
* **Backdrop Blur:** For modals or sticky headers, use a "frosted glass" effect over the deep ocean background: `bg-abyss-900/80 backdrop-blur-md`.

---

## Tailwind Configuration Snippet

Here is how to set this up in your Vite/TanStack Router project:

```javascript
// tailwind.config.js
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
```
