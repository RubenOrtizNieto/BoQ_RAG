'use client';

import { usePathname } from 'next/navigation';
import {
  Sidebar,
  SidebarHeader,
  SidebarContent,
  SidebarMenu,
  SidebarMenuItem,
  SidebarMenuButton,
  SidebarFooter,
} from '@/components/ui/sidebar';
import {
  ListChecks,
  History,
  FileUp,
  Settings,
  LogOut,
  Package,
} from 'lucide-react';
import Link from 'next/link';
import { Button } from './ui/button';

const menuItems = [
  {
    href: '/dashboard',
    label: 'Registro de cambios',
    icon: History,
  },
  {
    href: '/review/v3',
    label: 'Revisión V3-céntrica',
    icon: ListChecks,
  },
  {
    href: '/review/v2',
    label: 'Revisión V2-céntrica',
    icon: ListChecks,
  },
  {
    href: '/data',
    label: 'Import',
    icon: FileUp,
  },
];

export function AppSidebar() {
  const pathname = usePathname();

  // A little helper to manage the base path for active states
  const getBasePath = (path: string) => {
    if (path === '/') return '/';
    const segments = path.split('/');
    if (segments.length > 2) {
      // For paths like /review/v3/project-alpha, we want the base to be /review/v3
      return `/${segments[1]}/${segments[2]}`;
    }
    return path;
  };

  const currentBasePath = getBasePath(pathname);

  const fixPath = (path: string) => {
    const fixed = path === '/' ? '/_dummy' : path;
    const appPath = `/app${fixed}`;
    return appPath.replace('/_dummy', '');
  }

  const isActive = (href: string) => {
    if (href === '/') {
      return pathname === '/';
    }
    // Make it match base path for nested routes
    return pathname.startsWith(href);
  };

  return (
    <Sidebar>
      <SidebarHeader className="border-b">
        <div className="flex h-12 items-center gap-2.5 px-3">
          <Package className="h-6 w-6 text-primary" />
          <h2 className="text-lg font-semibold tracking-tight text-foreground">
            BoQ Digitalization
          </h2>
        </div>
      </SidebarHeader>
      <SidebarContent className="p-2">
        <SidebarMenu>
          {menuItems.map((item) => (
            <SidebarMenuItem key={item.href}>
              <Link href={item.href} legacyBehavior passHref>
                <SidebarMenuButton
                  isActive={isActive(item.href)}
                  variant="default"
                  size="default"
                >
                  <item.icon className="h-4 w-4" />
                  <span>{item.label}</span>
                </SidebarMenuButton>
              </Link>
            </SidebarMenuItem>
          ))}
        </SidebarMenu>
      </SidebarContent>
      <SidebarFooter className="p-2">
        <SidebarMenu>
          <SidebarMenuItem>
            <Link href="/account" legacyBehavior passHref>
              <SidebarMenuButton
                isActive={pathname === '/account'}
              >
                <Settings className="h-4 w-4" />
                <span>Account</span>
              </SidebarMenuButton>
            </Link>
          </SidebarMenuItem>
          <SidebarMenuItem>
            <Link href="/login" legacyBehavior passHref>
              <SidebarMenuButton>
                <LogOut className="h-4 w-4" />
                <span>Log Out</span>
              </SidebarMenuButton>
            </Link>
          </SidebarMenuItem>
        </SidebarMenu>
      </SidebarFooter>
    </Sidebar>
  );
}
