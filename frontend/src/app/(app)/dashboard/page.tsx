'use client';

import { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { Job, JobStatus } from '@/types/job';
import { getJobs } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { Progress } from '@/components/ui/progress';
import { FormatRelativeTime } from '@/components/format-relative-time'; // Assuming we have or will create this, or use basic date
import { Plus, FileText, Loader2, Play, CheckCircle, XCircle } from 'lucide-react';
import { Separator } from '@/components/ui/separator';

export default function DashboardPage() {
  const router = useRouter();
  const [jobs, setJobs] = useState<Job[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedTech, setSelectedTech] = useState<string>('ALL');

  const fetchJobs = async () => {
    setLoading(true);
    try {
      const data = await getJobs(selectedTech === 'ALL' ? undefined : selectedTech);
      setJobs(data);
    } catch (error) {
      console.error("Error fetching jobs:", error);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchJobs();
    // Poll every 10 seconds for updates
    const interval = setInterval(fetchJobs, 10000);
    return () => clearInterval(interval);
  }, [selectedTech]);

  const handleCreateNew = () => {
    router.push('/process');
  };

  const handleJobClick = (jobId: string) => {
    router.push(`/process/${jobId}`);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-3xl font-bold tracking-tight">Dashboard</h2>
          <p className="text-muted-foreground">
            Gestiona tus procesos de BoQ y revisa el estado de las tareas.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Select value={selectedTech} onValueChange={setSelectedTech}>
            <SelectTrigger className="w-[180px]">
              <SelectValue placeholder="Filtrar por Tecnología" />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="ALL">Todas las Tecnologías</SelectItem>
              <SelectItem value="PV">Fotovoltaica (PV)</SelectItem>
              <SelectItem value="CIVIL">Obra Civil</SelectItem>
              <SelectItem value="ELEC">Eléctrico</SelectItem>
            </SelectContent>
          </Select>
          <Button onClick={handleCreateNew}>
            <Plus className="mr-2 h-4 w-4" /> Nuevo Proceso
          </Button>
        </div>
      </div>

      <Separator />

      {loading && jobs.length === 0 ? (
        <div className="flex justify-center p-12">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
        </div>
      ) : jobs.length === 0 ? (
        <div className="text-center p-12 border-2 border-dashed rounded-lg bg-slate-50">
          <h3 className="text-lg font-medium">No hay procesos recientes</h3>
          <p className="text-muted-foreground mb-4">Sube un nuevo BoQ para comenzar.</p>
          <Button onClick={handleCreateNew} variant="outline">
            <Plus className="mr-2 h-4 w-4" /> Crear proceso
          </Button>
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
          {jobs.map((job) => (
            <JobCard key={job.id} job={job} onClick={() => handleJobClick(job.id)} />
          ))}
        </div>
      )}
    </div>
  );
}

function JobCard({ job, onClick }: { job: Job, onClick: () => void }) {
  const statusColor = {
    'pending': 'bg-slate-500',
    'processing': 'bg-blue-500',
    'completed': 'bg-green-500',
    'failed': 'bg-red-500',
  };

  const StatusIcon = {
    'pending': Loader2,
    'processing': Loader2,
    'completed': CheckCircle,
    'failed': XCircle,
  }[job.status];

  return (
    <Card className="cursor-pointer hover:shadow-md transition-shadow" onClick={onClick}>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-sm font-medium truncate pr-2">
          {job.technology} - {job.id.slice(0, 8)}
        </CardTitle>
        <Badge variant={job.status === 'failed' ? 'destructive' : 'secondary'} className="capitalize">
          {job.status}
        </Badge>
      </CardHeader>
      <CardContent>
        <div className="text-2xl font-bold mb-2">
          {job.progress.toFixed(0)}%
        </div>
        <Progress value={job.progress} className="h-2 mb-4" />

        <div className="space-y-1">
          <p className="text-xs text-muted-foreground line-clamp-2">
            {job.message}
          </p>
          <div className="flex items-center text-xs text-muted-foreground mt-2">
            <StatusIcon className={`mr-1 h-3 w-3 ${job.status === 'processing' ? 'animate-spin' : ''}`} />
            {/* Fallback for date formatting if component not available */}
            <span>{new Date(job.created_at).toLocaleString()}</span>
          </div>
        </div>
      </CardContent>
    </Card>
  );
}
