'use client';

import { useState, useEffect, Suspense } from 'react';
import { useSearchParams, useRouter } from 'next/navigation';
import api, { API_BASE_URL } from '@/lib/api';
import { useDataMode } from '@/contexts/data-mode-context';
import { ModeBadge } from '@/components/mode-badge';
import { mockMappingReport } from '@/lib/mock-data';
import { MappingItem, MappingReport, FeedbackSubmission } from '@/types/mapping';
import { MappingCard } from '@/components/MappingCard';
import { Button } from '@/components/ui/button';
import { Progress } from '@/components/ui/progress';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { ChevronLeft, ChevronRight, Save, Download, Loader2, CheckCircle2 } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';

export default function Page() {
  return (
    <Suspense fallback={
      <div className="flex items-center justify-center min-h-[60vh]">
        <Loader2 className="h-12 w-12 animate-spin mx-auto text-primary" />
      </div>
    }>
      <ReviewV2Page />
    </Suspense>
  );
}

function ReviewV2Page() {
  const searchParams = useSearchParams();
  const router = useRouter();
  const { toast } = useToast();
  const { isDemo } = useDataMode();
  const jobId = searchParams.get('jobId');

  const [mappings, setMappings] = useState<MappingItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [filterStatus, setFilterStatus] = useState<string>('all');

  useEffect(() => {
    async function fetchData() {
      // In demo mode, use mock data
      if (isDemo) {
        const report: MappingReport = mockMappingReport;
        processReport(report);
        setLoading(false);
        return;
      }

      // Real mode: fetch from API
      if (!jobId) {
        setError('No se proporcionó ID del proceso. Por favor, inicia un nuevo proceso desde la página de procesamiento.');
        setLoading(false);
        return;
      }

      try {
        const response = await api.get(`/result/${jobId}/json`);
        const report: MappingReport = response.data;
        processReport(report);
        setLoading(false);
      } catch (err: any) {
        console.error(err);
        setError(err.response?.data?.detail || 'Failed to load mapping data');
        setLoading(false);
      }
    }

    function processReport(report: MappingReport) {

      const items: MappingItem[] = (report.mappings as any[]).map((m: any) => ({
        ...m,
        selected_v3_id: m.best_match_v3_id,
        status: m.best_match_v3_id ? 'confirmed' : 'pending',
        comment: '',
        top_5_suggestions: (m.top_5_suggestions || []).map((s: any) => ({
          id: s.v3_item_id,
          description: s.v3_description,
          unit: s.v3_full_item?.unit || '',
          quantity: s.v3_full_item?.quantity || 0,
          unit_price: s.v3_full_item?.unit_price || 0,
          score: s.score,
          reasoning: s.reasoning,
          source: s.source as 'LLM' | 'embedding',
          chapter: s.v3_chapter || '',
          subchapter: s.v3_subchapter || '',
          prev_neighbor: s.prev_item ? {
            id: s.prev_item.id,
            description: s.prev_item.description,
            unit: s.prev_item.unit
          } : null,
          next_neighbor: s.next_item ? {
            id: s.next_item.id,
            description: s.next_item.description,
            unit: s.next_item.unit
          } : null
        }))
      }));

      setMappings(items);
    }

    fetchData();
  }, [jobId, isDemo]);

  const filteredMappings = mappings.filter(m => {
    if (filterStatus === 'all') return true;
    return m.status === filterStatus;
  });

  const currentMapping = filteredMappings[currentIndex];
  const confirmedCount = mappings.filter(m => m.status === 'confirmed').length;
  const progressPercent = mappings.length > 0 ? (confirmedCount / mappings.length) * 100 : 0;

  const updateMapping = (index: number, updates: Partial<MappingItem>) => {
    const actualIndex = mappings.indexOf(filteredMappings[index]);
    setMappings(prev => {
      const newMappings = [...prev];
      newMappings[actualIndex] = { ...newMappings[actualIndex], ...updates };
      return newMappings;
    });
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      if (isDemo) {
        // Mock save in demo mode
        await new Promise(resolve => setTimeout(resolve, 500));
        toast({
          title: 'Demo Mode',
          description: 'Feedback guardado en modo demo (no se persiste).',
        });
      } else {
        // Real save
        if (!jobId) return;
        const feedback: FeedbackSubmission = {
          job_id: jobId,
          corrections: mappings.map(m => ({
            v2_item_id: m.v2_item_id,
            selected_v3_id: m.selected_v3_id,
            status: m.status,
            comment: m.comment
          }))
        };

        await api.post(`/feedback/${jobId}`, feedback);

        toast({
          title: 'Feedback guardado',
          description: `Se guardaron ${mappings.length} correcciones exitosamente.`,
        });
      }
    } catch (err: any) {
      console.error(err);
      toast({
        variant: 'destructive',
        title: 'Error al guardar',
        description: err.response?.data?.detail || 'No se pudo guardar el feedback',
      });
    } finally {
      setSaving(false);
    }
  };

  const handleNext = () => {
    if (currentIndex < filteredMappings.length - 1) {
      setCurrentIndex(currentIndex + 1);
    }
  };

  const handlePrevious = () => {
    if (currentIndex > 0) {
      setCurrentIndex(currentIndex - 1);
    }
  };

  const handleDownload = (withTraceability: boolean = true) => {
    if (isDemo) {
      toast({
        title: 'Demo Mode',
        description: 'Descarga no disponible en modo demo.',
      });
      return;
    }
    window.open(`${API_BASE_URL}/result/${jobId}?traceability=${withTraceability}`, '_blank');
  };

  if (loading) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center space-y-4">
          <Loader2 className="h-12 w-12 animate-spin mx-auto text-primary" />
          <p className="text-muted-foreground">Cargando datos de mapeo...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <Card className="max-w-md">
          <CardHeader>
            <CardTitle className="text-destructive">Error</CardTitle>
          </CardHeader>
          <CardContent>
            <p>{error}</p>
            <Button onClick={() => router.push('/process')} className="mt-4">
              Volver a Proceso
            </Button>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!mappings.length) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <Card className="max-w-md">
          <CardHeader>
            <CardTitle>Sin datos</CardTitle>
          </CardHeader>
          <CardContent>
            <p>No se encontraron mapeos para revisar.</p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-3xl font-bold">Revisión de Mapeo</h1>
            <ModeBadge />
          </div>
          <p className="text-muted-foreground">Job ID: {jobId}</p>
        </div>
        <div className="flex gap-2">
          <DropdownMenu>
            <DropdownMenuTrigger asChild>
              <Button variant="outline">
                <Download className="mr-2 h-4 w-4" /> Descargar Excel
              </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end">
              <DropdownMenuItem onClick={() => handleDownload(true)}>
                Con Trazabilidad (IA)
              </DropdownMenuItem>
              <DropdownMenuItem onClick={() => handleDownload(false)}>
                Exportación Limpia
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <Button onClick={handleSave} disabled={saving}>
            {saving ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Save className="h-4 w-4 mr-2" />}
            Guardar Progreso
          </Button>
        </div>
      </div>

      <Card>
        <CardContent className="pt-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex-1 space-y-2">
              <div className="flex items-center justify-between text-sm">
                <span className="font-medium">Progreso de Revisión</span>
                <span className="text-muted-foreground">{confirmedCount}/{mappings.length} confirmados</span>
              </div>
              <Progress value={progressPercent} className="h-2" />
            </div>
            <div className="ml-6 flex items-center gap-2">
              <label className="text-sm font-medium">Filtro:</label>
              <Select value={filterStatus} onValueChange={(val) => { setFilterStatus(val); setCurrentIndex(0); }}>
                <SelectTrigger className="w-32">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="all">Todos</SelectItem>
                  <SelectItem value="pending">Pendientes</SelectItem>
                  <SelectItem value="confirmed">Confirmados</SelectItem>
                  <SelectItem value="rejected">Rechazados</SelectItem>
                </SelectContent>
              </Select>
            </div>
          </div>
        </CardContent>
      </Card>

      {
        currentMapping && (
          <>
            <div className="flex items-center justify-between text-sm text-muted-foreground">
              <span>Item {currentIndex + 1} de {filteredMappings.length} {filterStatus !== 'all' ? `(${filterStatus})` : ''}</span>
            </div>

            <MappingCard
              mapping={currentMapping}
              onStatusChange={(status) => updateMapping(currentIndex, { status })}
              onSelectionChange={(v3_id) => updateMapping(currentIndex, { selected_v3_id: v3_id })}
              onCommentChange={(comment) => updateMapping(currentIndex, { comment })}
            />
          </>
        )
      }

      <div className="flex items-center justify-between">
        <Button
          onClick={handlePrevious}
          disabled={currentIndex === 0}
          variant="outline"
        >
          <ChevronLeft className="h-4 w-4 mr-2" />
          Anterior
        </Button>

        <div className="flex gap-2">
          {currentMapping?.status === 'pending' && (
            <Button
              onClick={() => updateMapping(currentIndex, {
                status: 'confirmed',
                selected_v3_id: currentMapping.top_5_suggestions[0]?.id
              })}
              variant="default"
            >
              <CheckCircle2 className="h-4 w-4 mr-2" />
              Confirmar y Siguiente
            </Button>
          )}
        </div>

        <Button
          onClick={handleNext}
          disabled={currentIndex >= filteredMappings.length - 1}
          variant="outline"
        >
          Siguiente
          <ChevronRight className="h-4 w-4 ml-2" />
        </Button>
      </div>
    </div >
  );
}
