# Component Library Documentation

## Overview

The frontend uses [shadcn/ui](https://ui.shadcn.com/) components built on top of Radix UI primitives with Tailwind CSS styling.

## Component Categories

### Layout Components

#### AppSidebar

Main navigation sidebar with collapsible sections.

**Location:** `src/components/app-sidebar.tsx`

**Usage:**
```tsx
import { AppSidebar } from '@/components/app-sidebar';

<SidebarProvider>
  <AppSidebar />
  <main>{children}</main>
</SidebarProvider>
```

**Features:**
- ✅ Collapsible/expandable
- ✅ Active route highlighting
- ✅ Keyboard shortcuts (⌘+B)
- ✅ Mobile responsive

**Navigation Items:**
- Dashboard (`/dashboard`)
- Nuevo Proceso (`/process`)
- Revisar BoQs (`/review/v3`)

---

### Data Display Components

#### MappingCard

Displays a V2→V3 mapping with suggestions.

**Location:** `src/components/MappingCard.tsx`

**Props:**
```typescript
interface MappingCardProps {
  mapping: MappingItem;
  onUpdate: (updates: Partial<MappingItem>) => void;
  onConfirm: () => void;
}
```

**Usage:**
```tsx
<MappingCard
  mapping={currentMapping}
  onUpdate={(updates) => updateMapping(index, updates)}
  onConfirm={handleNext}
/>
```

**Features:**
- V2 item details display
- Top 5 V3 suggestions with scores
- Selection interface
- Comment field
- Neighbor item context

---

#### ModeBadge

Visual indicator for demo/real mode.

**Location:** `src/components/mode-badge.tsx`

**Usage:**
```tsx
import { ModeBadge } from '@/components/mode-badge';

<div className="flex items-center gap-2">
  <h1>Page Title</h1>
  <ModeBadge />
</div>
```

**Behavior:**
- Only shows in demo mode
- Purple badge with sparkles icon
- Text: "Demo Data"

---

#### DataModeToggle

Dropdown to switch between demo and real modes.

**Location:** `src/components/data-mode-toggle.tsx`

**Usage:**
```tsx
import { DataModeToggle } from '@/components/data-mode-toggle';

<header>
  <DataModeToggle />
</header>
```

**Features:**
- Dropdown menu with 2 options
- Icons: Sparkles (demo), Database (real)
- Active badge on current mode
- Persists selection in localStorage

---

### shadcn/ui Components

All UI primitives are located in `src/components/ui/`.

#### Button

**Usage:**
```tsx
import { Button } from '@/components/ui/button';

<Button variant="default">Click me</Button>
<Button variant="outline">Secondary</Button>
<Button variant="destructive">Delete</Button>
<Button variant="ghost">Subtle</Button>
```

**Variants:**
- `default` - Primary button
- `outline` - Outlined button
- `destructive` - Danger/delete
- `ghost` - Transparent
- `link` - Link style
- `secondary` - Secondary action

#### Card

**Usage:**
```tsx
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';

<Card>
  <CardHeader>
    <CardTitle>Title</CardTitle>
  </CardHeader>
  <CardContent>
    Content here
  </CardContent>
</Card>
```

#### Input

**Usage:**
```tsx
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';

<div>
  <Label htmlFor="email">Email</Label>
  <Input id="email" type="email" placeholder="you@example.com" />
</div>
```

#### Select

**Usage:**
```tsx
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

<Select value={value} onValueChange={setValue}>
  <SelectTrigger>
    <SelectValue placeholder="Select option" />
  </SelectTrigger>
  <SelectContent>
    <SelectItem value="option1">Option 1</SelectItem>
    <SelectItem value="option2">Option 2</SelectItem>
  </SelectContent>
</Select>
```

#### Table

**Usage:**
```tsx
import { Table, TableHeader, TableHead, TableBody, TableRow, TableCell } from '@/components/ui/table';

<Table>
  <TableHeader>
    <TableRow>
      <TableHead>Name</TableHead>
      <TableHead>Status</TableHead>
    </TableRow>
  </TableHeader>
  <TableBody>
    <TableRow>
      <TableCell>Item 1</TableCell>
      <TableCell>Active</TableCell>
    </TableRow>
  </TableBody>
</Table>
```

#### Progress

**Usage:**
```tsx
import { Progress } from '@/components/ui/progress';

<Progress value={75} />
```

#### Badge

**Usage:**
```tsx
import { Badge } from '@/components/ui/badge';

<Badge variant="default">New</Badge>
<Badge variant="secondary">Beta</Badge>
<Badge variant="destructive">Error</Badge>
<Badge variant="outline">Draft</Badge>
```

#### Dialog

**Usage:**
```tsx
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/dialog';

<Dialog>
  <DialogTrigger asChild>
    <Button>Open</Button>
  </DialogTrigger>
  <DialogContent>
    <DialogHeader>
      <DialogTitle>Dialog Title</DialogTitle>
    </DialogHeader>
    <p>Dialog content</p>
  </DialogContent>
</Dialog>
```

#### Dropdown Menu

**Usage:**
```tsx
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';

<DropdownMenu>
  <DropdownMenuTrigger asChild>
    <Button>Menu</Button>
  </DropdownMenuTrigger>
  <DropdownMenuContent>
    <DropdownMenuItem>Option 1</DropdownMenuItem>
    <DropdownMenuItem>Option 2</DropdownMenuItem>
  </DropdownMenuContent>
</DropdownMenu>
```

#### Toast

**Usage:**
```tsx
import { useToast } from '@/hooks/use-toast';

function MyComponent() {
  const { toast } = useToast();
  
  const showToast = () => {
    toast({
      title: "Success!",
      description: "Operation completed",
    });
  };
  
  return <Button onClick={showToast}>Show Toast</Button>;
}
```

**Variants:**
```tsx
// Success
toast({
  title: "Success",
  description: "Changes saved",
});

// Error
toast({
  variant: "destructive",
  title: "Error",
  description: "Something went wrong",
});
```

---

## Custom Hooks

### useDataMode

Access demo/real mode state.

**Location:** `src/contexts/data-mode-context.tsx`

**Usage:**
```tsx
import { useDataMode } from '@/contexts/data-mode-context';

function MyComponent() {
  const { isDemo, mode, toggleMode, setMode } = useDataMode();
  
  return (
    <div>
      {isDemo ? <p>Demo mode</p> : <p>Real mode</p>}
      <button onClick={toggleMode}>Toggle</button>
    </div>
  );
}
```

**API:**
```typescript
interface DataModeContextType {
  mode: 'demo' | 'real';
  toggleMode: () => void;
  setMode: (mode: 'demo' | 'real') => void;
  isDemo: boolean;
  isReal: boolean;
}
```

---

## Styling Guidelines

### Tailwind Classes

**Colors:**
```tsx
<div className="bg-primary text-primary-foreground">Primary</div>
<div className="bg-secondary text-secondary-foreground">Secondary</div>
<div className="bg-destructive text-destructive-foreground">Danger</div>
<div className="bg-muted text-muted-foreground">Muted</div>
```

**Spacing:**
```tsx
<div className="p-4">Padding 1rem (16px)</div>
<div className="m-8">Margin 2rem (32px)</div>
<div className="gap-2">Gap 0.5rem (8px)</div>
```

**Typography:**
```tsx
<h1 className="text-3xl font-bold">Heading</h1>
<p className="text-sm text-muted-foreground">Caption</p>
```

---

## Adding New Components

### From shadcn/ui

```bash
npx shadcn-ui@latest add [component-name]
```

**Example:**
```bash
npx shadcn-ui@latest add alert-dialog
```

This adds the component to `src/components/ui/`.

### Custom Components

1. Create file in `src/components/`
2. Export component
3. Import where needed

**Example:**
```tsx
// src/components/custom-card.tsx
export function CustomCard({ title, children }: Props) {
  return (
    <Card>
      <CardHeader>
        <CardTitle>{title}</CardTitle>
      </CardHeader>
      <CardContent>{children}</CardContent>
    </Card>
  );
}
```

---

## Component Best Practices

1. **Use TypeScript** - Always define prop types
2. **Composition** - Use `children` prop for flexibility
3. **Variants** - Use variant props for different styles
4. **Accessibility** - Use semantic HTML and ARIA attributes
5. **Responsive** - Use Tailwind responsive classes (`md:`, `lg:`)
6. **Icons** - Use lucide-react for consistency

**Example:**
```tsx
import { Download } from 'lucide-react';

<Button>
  <Download className="h-4 w-4 mr-2" />
  Download
</Button>
```

---

## Icons

We use [lucide-react](https://lucide.dev/) for all icons.

**Common Icons:**
```tsx
import { 
  Upload, Download, Save, ChevronLeft, ChevronRight,
  CheckCircle2, AlertTriangle, Loader2, X, Plus,
  Settings, User, LogOut, Menu, Search
} from 'lucide-react';

<Upload className="h-4 w-4" />
<Loader2 className="h-4 w-4 animate-spin" />
```

**Icon Sizes:**
- `h-4 w-4` - Small (16px)
- `h-5 w-5` - Medium (20px)
- `h-6 w-6` - Large (24px)

---

## Resources

- [shadcn/ui Documentation](https://ui.shadcn.com/)
- [Radix UI Primitives](https://www.radix-ui.com/)
- [Tailwind CSS](https://tailwindcss.com/)
- [lucide-react Icons](https://lucide.dev/)
