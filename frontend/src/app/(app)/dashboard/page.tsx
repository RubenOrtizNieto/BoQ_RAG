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

const kpiData = [
  {
    title: 'V3 Items',
    value: '10,450',
    icon: <Package className="h-6 w-6 text-muted-foreground" />,
  },
  {
    title: 'V2 Items',
    value: '8,320',
    icon: <Package className="h-6 w-6 text-muted-foreground" />,
  },
  {
    title: 'Confirmed Mappings',
    value: '75.4%',
    icon: <CheckCircle2 className="h-6 w-6 text-muted-foreground" />,
  },
  {
    title: 'Total Suggestions',
    value: '45,123',
    icon: <ListTree className="h-6 w-6 text-muted-foreground" />,
  },
];

const recentChanges = [
  {
    id: 1,
    user: 'Alice',
    item: 'W.CONMAN.692',
    action: 'Confirmed',
    timestamp: '2 mins ago',
  },
  {
    id: 2,
    user: 'Bob',
    item: 'ELEWOR.MCS_FO_010',
    action: 'Reviewed',
    timestamp: '15 mins ago',
  },
  {
    id: 3,
    user: 'Alice',
    item: 'W.METSTA.643',
    action: 'Suggestion Added',
    timestamp: '1 hour ago',
  },
  {
    id: 4,
    user: 'Charlie',
    item: 'CIVIL.EXCAVATION.01',
    action: 'Confirmed',
    timestamp: '3 hours ago',
  },
  {
    id: 5,
    user: 'Bob',
    item: 'MECH.PIPING.SUPPORT',
    action: 'Commented',
    timestamp: '5 hours ago',
  },
];

export default function DashboardPage() {
  return (
    <div className="flex flex-col gap-8">
      <h1 className="text-3xl font-bold tracking-tight">Registro de cambios</h1>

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
        </CardContent>
      </Card>
    </div>
  );
}
