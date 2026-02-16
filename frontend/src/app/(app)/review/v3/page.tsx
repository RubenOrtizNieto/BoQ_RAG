'use client';

import { useRouter } from 'next/navigation';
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
import { ListChecks } from 'lucide-react';
import { Progress } from '@/components/ui/progress';

const digitizedBoqs = [
  {
    id: 'project-alpha',
    name: 'Project Alpha',
    items: 250,
    confirmed: 245,
    lastUpdate: '2024-07-28',
  },
  {
    id: 'project-beta',
    name: 'Project Beta',
    items: 1500,
    confirmed: 1250,
    lastUpdate: '2024-07-27',
  },
  {
    id: 'project-gamma',
    name: 'Project Gamma',
    items: 80,
    confirmed: 30,
    lastUpdate: '2024-07-25',
  },
];

export default function ReviewV3Page() {
  const router = useRouter();

  const handleBoqClick = (boqId: string) => {
    router.push(`/review/v3/${boqId}`);
  };

  const getStatus = (confirmed: number, total: number) => {
    const percentage = (confirmed / total) * 100;
    if (percentage > 95) return <Badge variant="accent">Completado</Badge>;
    if (percentage > 50) return <Badge variant="secondary">En Progreso</Badge>;
    return <Badge variant="destructive">Pendiente</Badge>;
  };

  return (
    <div className="flex flex-col gap-8">
      <h1 className="text-3xl font-bold tracking-tight">Consultar BoQs Digitalizados</h1>
      <p className="text-muted-foreground -mt-6">
        Seleccione un BoQ para revisar los mapeos de sus capítulos e items.
      </p>

      <Card>
        <CardHeader>
          <div className="flex items-center gap-2">
            <ListChecks className="h-5 w-5" />
            <CardTitle>Lista de BoQs</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Nombre del BoQ</TableHead>
                <TableHead>Progreso</TableHead>
                <TableHead>Estado</TableHead>
                <TableHead className="text-right">Última Actualización</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {digitizedBoqs.map((boq) => (
                <TableRow key={boq.id} onClick={() => handleBoqClick(boq.id)} className="cursor-pointer">
                  <TableCell className="font-semibold">{boq.name}</TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Progress value={(boq.confirmed / boq.items) * 100} className="w-40" />
                      <span className="text-xs text-muted-foreground">{boq.confirmed} / {boq.items}</span>
                    </div>
                  </TableCell>
                  <TableCell>
                    {getStatus(boq.confirmed, boq.items)}
                  </TableCell>
                  <TableCell className="text-right text-muted-foreground">
                    {boq.lastUpdate}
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
