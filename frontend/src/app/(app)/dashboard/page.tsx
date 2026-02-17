'use client';

import { useDataMode } from '@/contexts/data-mode-context';
import { ModeBadge } from '@/components/mode-badge';
import { mockDashboardMetrics } from '@/lib/mock-data';
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { Badge } from '@/components/ui/badge';
import { CheckCircle2, Package, History, ListTree } from 'lucide-react';

export default function DashboardPage() {
  const { isDemo } = useDataMode();

  // Use mock data in demo mode, would fetch from API in real mode
  const kpiData = isDemo ? mockDashboardMetrics.kpis.map((kpi, index) => ({
    ...kpi,
    icon: index === 0 ? <Package className="h-6 w-6 text-muted-foreground" /> :
      index === 1 ? <Package className="h-6 w-6 text-muted-foreground" /> :
        index === 2 ? <CheckCircle2 className="h-6 w-6 text-muted-foreground" /> :
          <ListTree className="h-6 w-6 text-muted-foreground" />
  })) : [
    // Would fetch from /dashboard/metrics API in real mode
    { title: 'V3 Items', value: '...', icon: <Package className="h-6 w-6 text-muted-foreground" /> },
    { title: 'V2 Items', value: '...', icon: <Package className="h-6 w-6 text-muted-foreground" /> },
    { title: 'Confirmed Mappings', value: '...', icon: <CheckCircle2 className="h-6 w-6 text-muted-foreground" /> },
    { title: 'Total Suggestions', value: '...', icon: <ListTree className="h-6 w-6 text-muted-foreground" /> },
  ];

  const recentChanges = isDemo ? mockDashboardMetrics.recentChanges : [];

  return (
    <div className="flex flex-col gap-8">
      <div className="flex items-center gap-2">
        <h1 className="text-3xl font-bold tracking-tight">Registro de cambios</h1>
        <ModeBadge />
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {kpiData.map((kpi) => (
          <Card key={kpi.title}>
            <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
              <CardTitle className="text-sm font-medium">{kpi.title}</CardTitle>
              {kpi.icon}
            </CardHeader>
            <CardContent>
              <div className="text-2xl font-bold">{kpi.value}</div>
            </CardContent>
          </Card>
        ))}
      </div>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <History className="h-5 w-5" />
            <CardTitle>Cambios Recientes</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          {recentChanges.length > 0 ? (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>User</TableHead>
                  <TableHead>Item</TableHead>
                  <TableHead>Action</TableHead>
                  <TableHead className="text-right">Timestamp</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {recentChanges.map((change) => (
                  <TableRow key={change.id}>
                    <TableCell className="font-medium">{change.user}</TableCell>
                    <TableCell className="font-mono text-xs">
                      {change.item}
                    </TableCell>
                    <TableCell>
                      <Badge variant="secondary">{change.action}</Badge>
                    </TableCell>
                    <TableCell className="text-right text-muted-foreground">
                      {change.timestamp}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            <p className="text-sm text-muted-foreground">No hay cambios recientes disponibles.</p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
