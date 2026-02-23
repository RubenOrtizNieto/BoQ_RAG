'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import { useDataMode } from '@/contexts/data-mode-context';
import { ModeBadge } from '@/components/mode-badge';
import { mockBoqsList } from '@/lib/mock-data';
import { getJobs } from '@/lib/api';
import { Job } from '@/types/job';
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
import { ListChecks, Loader2 } from 'lucide-react';
import { Progress } from '@/components/ui/progress';
import { useToast } from '@/hooks/use-toast';

export default function ReviewV3Page() {
  const router = useRouter();
  const { isDemo } = useDataMode();
  const { toast } = useToast();

  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchJobs() {
      if (isDemo) {
        setLoading(false);
        return;
      }

      try {
        setLoading(true);
        const fetchedJobs = await getJobs();
        // Filtrar por completados u otros estados según se necesite
        // Para revisión, solemos querer jobs 'completed'
        setJobs(fetchedJobs.filter(j => j.status === 'completed' || j.status === 'processing'));
      } catch (err: any) {
        console.error(err);
        toast({
          variant: 'destructive',
          title: 'Error',
          description: 'No se pudieron cargar los trabajos.'
        });
      } finally {
        setLoading(false);
      }
    }

    fetchJobs();
  }, [isDemo, toast]);

  const handleBoqClick = (boqId: string) => {
    router.push(`/review/v3/${boqId}`);
  };

  const getStatusDemo = (confirmed: number, total: number) => {
    const percentage = (confirmed / total) * 100;
    if (percentage > 95) return <Badge variant="accent">Completado</Badge>;
    if (percentage > 50) return <Badge variant="secondary">En Progreso</Badge>;
    return <Badge variant="destructive">Pendiente</Badge>;
  };

  const getJobStatusBadge = (status: string) => {
    switch (status) {
      case 'completed': return <Badge variant="accent">Completado</Badge>;
      case 'processing': return <Badge variant="secondary">Procesando</Badge>;
      case 'failed': return <Badge variant="destructive">Error</Badge>;
      default: return <Badge>Pendiente</Badge>;
    }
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
            <CardTitle>Lista de BoQs {isDemo ? '(Demo)' : ''}</CardTitle>
          </div>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="flex justify-center p-8 text-muted-foreground">
              <Loader2 className="h-8 w-8 animate-spin" />
            </div>
          ) : isDemo ? (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Nombre del BoQ</TableHead>
                  <TableHead>Progreso de Revisión</TableHead>
                  <TableHead>Estado</TableHead>
                  <TableHead className="text-right">Última Actualización</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {mockBoqsList.map((boq) => (
                  <TableRow key={boq.id} onClick={() => handleBoqClick(boq.id)} className="cursor-pointer">
                    <TableCell className="font-semibold">{boq.name}</TableCell>
                    <TableCell>
                      <div className="flex items-center gap-2">
                        <Progress value={(boq.confirmed / boq.items) * 100} className="w-40" />
                        <span className="text-xs text-muted-foreground">{boq.confirmed} / {boq.items}</span>
                      </div>
                    </TableCell>
                    <TableCell>
                      {getStatusDemo(boq.confirmed, boq.items)}
                    </TableCell>
                    <TableCell className="text-right text-muted-foreground">
                      {boq.lastUpdate}
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          ) : (
            jobs.length > 0 ? (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Proyecto / Job</TableHead>
                    <TableHead>Mapeo Base AI</TableHead>
                    <TableHead>Estado Job</TableHead>
                    <TableHead className="text-right">Fecha</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {jobs.map((job) => (
                    <TableRow key={job.id} onClick={() => job.status === 'completed' ? handleBoqClick(job.id) : null} className={job.status === 'completed' ? "cursor-pointer" : "opacity-70"}>
                      <TableCell className="font-semibold" title={job.project_title || job.v2_file_name || job.id}>
                        {job.technology} - {job.project_title || job.v2_file_name || job.id.substring(0, 8)}
                      </TableCell>
                      <TableCell>
                        <div className="flex items-center gap-2">
                          <Progress value={job.progress} className="w-40" />
                          <span className="text-xs text-muted-foreground">{Math.round(job.progress)}%</span>
                        </div>
                      </TableCell>
                      <TableCell>
                        {getJobStatusBadge(job.status)}
                      </TableCell>
                      <TableCell className="text-right text-muted-foreground">
                        {new Date(job.created_at).toLocaleString()}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            ) : (
              <p className="text-sm text-muted-foreground py-4 text-center">
                No hay jobs disponibles. Puede iniciar uno desde la página de Procesar.
              </p>
            )
          )}
        </CardContent>
      </Card>
    </div>
  );
}
