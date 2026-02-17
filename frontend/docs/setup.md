# Frontend Setup Guide

## Prerequisites

- **Node.js**: 18.x or higher
- **npm**: 9.x or higher (comes with Node.js)
- **Git**: For version control

## Installation Steps

### 1. Navigate to Frontend Directory

```bash
cd frontend
```

### 2. Install Dependencies

```bash
npm install
```

**Core Dependencies:**
- `next` (15.5.9) - React framework
- `react` & `react-dom` - UI library
- `typescript` - Type safety
- `tailwindcss` - Styling
- `shadcn/ui` - Component library
- `axios` - HTTP client
- `lucide-react` - Icons

### 3. Configure Environment

Create `.env.local` file:

```env
# API Configuration
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000

# Other config (optional)
NEXT_PUBLIC_APP_NAME=BoQ Digitalization
```

### 4. Run Development Server

```bash
npm run dev
```

**With Turbopack (faster):**
```bash
npm run dev --turbo
```

The app will be available at:
- **Local**: http://localhost:3000
- **Network**: http://192.168.x.x:3000

### 5. Build for Production

```bash
npm run build
npm start
```

---

## Project Structure

```
frontend/
├── src/
│   ├── app/                # Next.js App Router
│   │   ├── (app)/         # Authenticated routes
│   │   │   ├── layout.tsx # Main layout with sidebar
│   │   │   ├── dashboard/ # Dashboard page
│   │   │   ├── process/   # File upload page
│   │   │   └── review/    # Review pages
│   │   ├── layout.tsx     # Root layout
│   │   └── globals.css    # Global styles
│   ├── components/        # React components
│   │   ├── ui/           # shadcn/ui components
│   │   ├── app-sidebar.tsx
│   │   ├── data-mode-toggle.tsx
│   │   └── ...
│   ├── contexts/         # React contexts
│   │   └── data-mode-context.tsx
│   ├── lib/              # Utilities
│   │   ├── api.ts        # API client
│   │   ├── mock-data.ts  # Mock data
│   │   └── utils.ts      # Helpers
│   └── types/            # TypeScript types
│       └── mapping.ts
├── public/               # Static files
├── docs/                 # Documentation
├── package.json
├── tsconfig.json
├── tailwind.config.ts
└── next.config.ts
```

---

## Development Workflow

### Running the Dev Server

```bash
npm run dev
```

**Features:**
- ✅ Hot module replacement
- ✅ Fast refresh
- ✅ TypeScript type checking
- ✅ TailwindCSS compilation
- ✅ Route auto-discovery

### Code Quality

**Linting:**
```bash
npm run lint
```

**Type Checking:**
```bash
npm run type-check
```

### Building

**Development Build:**
```bash
npm run build
```

**Production Build:**
```bash
NODE_ENV=production npm run build
```

---

## Configuration Files

### `next.config.ts`

```typescript
const nextConfig = {
  reactStrictMode: true,
  // Add custom config here
}

export default nextConfig;
```

### `tailwind.config.ts`

```typescript
import type { Config } from "tailwindcss"

const config: Config = {
  content: [
    "./src/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      // Custom theme
    },
  },
  plugins: [require("tailwindcss-animate")],
}

export default config
```

### `tsconfig.json`

```json
{
  "compilerOptions": {
    "target": "ES2017",
    "lib": ["dom", "dom.iterable", "esnext"],
    "allowJs": true,
    "skipLibCheck": true,
    "strict": true,
    "forceConsistentCasingInFileNames": true,
    "noEmit": true,
    "esModuleInterop": true,
    "module": "esnext",
    "moduleResolution": "bundler",
    "resolveJsonModule": true,
    "isolatedModules": true,
    "jsx": "preserve",
    "incremental": true,
    "paths": {
      "@/*": ["./src/*"]
    }
  }
}
```

---

## Environment Variables

### Public Variables

Prefix with `NEXT_PUBLIC_` to expose to browser:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
NEXT_PUBLIC_FEATURE_FLAG=true
```

**Access in code:**
```typescript
const apiUrl = process.env.NEXT_PUBLIC_API_URL;
```

### Server-Only Variables

No prefix = server-side only:

```env
SECRET_KEY=my_secret_key
DATABASE_URL=postgresql://...
```

---

## Common Issues

### Port Already in Use

**Problem:** Port 3000 already in use

**Solution:**
```bash
# Use different port
PORT=3001 npm run dev
```

### Module Not Found

**Problem:** `Cannot find module '@/components/...'`

**Solution:**
```bash
# Reinstall dependencies
rm -rf node_modules package-lock.json
npm install
```

### TypeScript Errors

**Problem:** Type errors during build

**Solution:**
```bash
# Clear Next.js cache
rm -rf .next
npm run build
```

### Slow Compilation

**Problem:** Dev server slow to reload

**Solutions:**
1. Use Turbopack: `npm run dev --turbo`
2. Disable unused plugins
3. Reduce file watchers
4. Close other applications

---

## Scripts Reference

| Command | Description |
|---------|-------------|
| `npm run dev` | Start development server |
| `npm run build` | Build for production |
| `npm start` | Start production server |
| `npm run lint` | Run ESLint |
| `npm run type-check` | TypeScript checking |

---

## IDE Setup

### VS Code

**Recommended Extensions:**
- ES Lint
- Prettier
- Tailwind CSS IntelliSense
- TypeScript and JavaScript Language Features

**Settings (`.vscode/settings.json`):**
```json
{
  "editor.formatOnSave": true,
  "editor.defaultFormatter": "esbenp.prettier-vscode",
  "typescript.preferences.importModuleSpecifier": "relative"
}
```

---

## Next Steps

- Read [Component Library](./components.md) for UI components
- Read [API Integration](./api-integration.md) for backend communication
- Check [shadcn/ui docs](https://ui.shadcn.com/) for component usage
