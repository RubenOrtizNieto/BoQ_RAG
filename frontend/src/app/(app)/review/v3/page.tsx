'use client';

import { useRouter } from 'next/navigation';
import { useDataMode } from '@/contexts/data-mode-context';
import { ModeBadge } from '@/components/mode-badge';
import { mockBoqsList } from '@/lib/mock-data';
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

export default function ReviewV3Page() {
  const router = useRouter();
  const { isDemo } = useDataMode();

  // Use mock data in demo mode, would fetch from /jobs?status=completed API in real mode
  const digitizedBoqs = isDemo ? mockBoqsList : [];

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
      <div className="flex items-center gap-2">
        <h1 className="text-3xl font-bold tracking-tight">Consultar BoQs Digitalizados</h1>
        <ModeBadge />
      </div>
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
          {digitizedBoqs.length > 0 ? (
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
          ) : (
            <p className="text-sm text-muted-foreground">
              No hay BoQs disponibles. En modo Real, aquí se mostrarían los jobs completados.
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
