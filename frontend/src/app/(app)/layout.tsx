import { AppSidebar } from '@/components/app-sidebar';
import { NavUser } from '@/components/nav-user';
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbLink,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from '@/components/ui/breadcrumb';
import { Separator } from '@/components/ui/separator';
import {
  SidebarInset,
  SidebarProvider,
  SidebarTrigger,
} from '@/components/ui/sidebar';
import { DataModeProvider } from '@/contexts/data-mode-context';
import { DataModeToggle } from '@/components/data-mode-toggle';

export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    <DataModeProvider>
      <SidebarProvider>
        <AppSidebar />
        <SidebarInset>
          <header className="flex h-16 shrink-0 items-center gap-2 transition-[width,height] ease-linear group-has-[[data-collapsible=icon]]/sidebar-wrapper:h-12 border-b px-4 bg-background/50 backdrop-blur-sm sticky top-0 z-50">
            <div className="flex items-center gap-2 px-4">
              <SidebarTrigger className="-ml-1" />
              <Separator orientation="vertical" className="mr-2 h-4" />
              <Breadcrumb>
                <BreadcrumbList>
                  <BreadcrumbItem className="hidden md:block">
                    <BreadcrumbLink href="/dashboard">BoQ Intelligence</BreadcrumbLink>
                  </BreadcrumbItem>
                  <BreadcrumbSeparator className="hidden md:block" />
                  <BreadcrumbItem>
                    <BreadcrumbPage>Dashboard</BreadcrumbPage>
                  </BreadcrumbItem>
                </BreadcrumbList>
              </Breadcrumb>
            </div>
            <div className="ml-auto flex items-center gap-4">
              {/* Data Mode Toggle */}
              <DataModeToggle />

              {/* Link to Process Page */}
              <a href="/process" className="text-sm font-medium hover:underline text-primary">Nuevo Proceso</a>

              <NavUser
                user={{
                  name: 'Ruben Ortiz',
                  email: 'rortiz@example.com',
                  avatar: '',
                }}
              />
            </div>
          </header>
          <main className="flex-1 overflow-auto bg-muted/20 p-6 md:p-8">
            {children}
          </main>
        </SidebarInset>
      </SidebarProvider>
    </DataModeProvider>
  );
}
