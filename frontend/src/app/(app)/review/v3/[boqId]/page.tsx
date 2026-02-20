'use client';

import { useState, useEffect } from 'react';
import { useDataMode } from '@/contexts/data-mode-context';
import { getJobReportConfig, API_BASE_URL } from '@/lib/api';
import { mockMappingReport } from '@/lib/mock-data';
import axios from 'axios';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Check, Edit, Folder, FolderOpen, Info, Layers, Loader2, Save, XCircle } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';
import { Card, CardContent } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';

function buildHierarchicalData(report: any, boqId: string) {
  const chaptersMap = new Map<string, any>();

  (report.mappings || []).forEach((mapping: any, itemIdx: number) => {
    const chapName = mapping.v2_chapter || 'General';
    const subChapName = mapping.v2_subchapter || 'Uncategorized';

    if (!chaptersMap.has(chapName)) {
      chaptersMap.set(chapName, {
        id: `chapter-${chapName.replace(/[^a-zA-Z0-9]/g, '')}`,
        name: chapName,
        subchaptersMap: new Map<string, any>()
      });
    }

    const chapter = chaptersMap.get(chapName);
    if (!chapter.subchaptersMap.has(subChapName)) {
      chapter.subchaptersMap.set(subChapName, {
        id: `subchap-${chapName.replace(/[^a-zA-Z0-9]/g, '')}-${subChapName.replace(/[^a-zA-Z0-9]/g, '')}`,
        name: subChapName,
        items: []
      });
    }

    const subchapter = chapter.subchaptersMap.get(subChapName);

    const item = {
      id: mapping.v2_item_id || `item-${itemIdx}`,
      code: mapping.v2_item_id,
      description: mapping.v2_description,
      unit: mapping.v2_full_item?.unit || '',
      quantity: mapping.v2_full_item?.quantity || 0,
      unit_price: mapping.v2_full_item?.unit_price || 0,
      total_price: (mapping.v2_full_item?.quantity || 0) * (mapping.v2_full_item?.unit_price || 0),

      suggestions: (mapping.top_5_suggestions || []).map((s: any) => ({
        v2_item_id: s.v3_item_id,
        v2_description: s.v3_description,
        v2_unit: s.v3_full_item?.unit || '',
        score: s.score,
        reasoning: s.reasoning,
        neighbors: [
          s.prev_item ? { id: s.prev_item.id, desc: s.prev_item.description } : null,
          s.next_item ? { id: s.next_item.id, desc: s.next_item.description } : null
        ].filter(Boolean)
      })),
      bestMatch: mapping.best_match_v3_id || '',
      status: mapping.best_match_v3_id ? 'pending' : 'pending' // Initialize all to pending so user confirms them
    };

    subchapter.items.push(item);
  });

  return {
    id: boqId,
    name: report.project_title || 'BoQ Review',
    chapters: Array.from(chaptersMap.values()).map(c => ({
      id: c.id,
      name: c.name,
      subchapters: Array.from(c.subchaptersMap.values()).map((s: any) => ({
        id: s.id,
        name: s.name,
        items: s.items
      }))
    }))
  };
}

export default function BoQDetailPage({ params }: { params: { boqId: string } }) {
  const { toast } = useToast();
  const { isDemo } = useDataMode();
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [boqDetails, setBoqDetails] = useState<any>(null);

  const [mappings, setMappings] = useState<Record<string, string>>({});
  const [statuses, setStatuses] = useState<Record<string, 'confirmed' | 'pending' | 'custom'>>({});
  const [comments, setComments] = useState<Record<string, string>>({});
  const [customIds, setCustomIds] = useState<Record<string, string>>({});

  useEffect(() => {
    async function loadData() {
      try {
        setLoading(true);
        let report;
        if (isDemo) {
          report = mockMappingReport;
        } else {
          report = await getJobReportConfig(params.boqId);
        }

        const transformedData = buildHierarchicalData(report, params.boqId);
        setBoqDetails(transformedData);

        // Initialize states
        const initialMappings: Record<string, string> = {};
        const initialStatuses: Record<string, 'confirmed' | 'pending' | 'custom'> = {};

        transformedData.chapters.forEach(c => c.subchapters.forEach(s => s.items.forEach((i: any) => {
          initialMappings[i.id] = i.bestMatch || (i.suggestions[0]?.v2_item_id) || '';
          initialStatuses[i.id] = 'pending';
        })));

        setMappings(initialMappings);
        setStatuses(initialStatuses);

      } catch (err: any) {
        console.error(err);
        toast({
          title: 'Error al cargar BoQ',
          description: 'No se pudo cargar la información del mapeo.',
          variant: 'destructive'
        });
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [params.boqId, isDemo, toast]);

  const handleMappingChange = (itemId: string, value: string) => {
    setMappings(prev => ({ ...prev, [itemId]: value }));
    if (statuses[itemId] === 'confirmed') {
      setStatuses(prev => ({ ...prev, [itemId]: 'pending' }));
    }
  };

  const handleConfirm = (item: any) => {
    setStatuses(prev => ({ ...prev, [item.id]: 'confirmed' }));
    toast({
      title: 'Mapeo Confirmado',
      description: `Item ${item.code} mapeado a ${mappings[item.id]}.`,
    });
  };

  const handleEdit = (itemId: string) => {
    setStatuses(prev => ({ ...prev, [itemId]: 'pending' }));
  };

  const handleCustomReject = (itemId: string) => {
    setStatuses(prev => ({ ...prev, [itemId]: 'custom' }));
  };

  const handleConfirmCustom = (item: any) => {
    if (!customIds[item.id]) {
      toast({ title: 'Error', description: 'Debe ingresar un código V3', variant: 'destructive' });
      return;
    }
    if (!comments[item.id]) {
      toast({ title: 'Atención', description: 'Es recomendable agregar un comentario para el RAG.', variant: 'default' });
    }
    setStatuses(prev => ({ ...prev, [item.id]: 'confirmed' }));
    toast({
      title: 'Corrección Guardada',
      description: `Item ${item.code} mapeado manualmente a ${customIds[item.id]}.`,
    });
  };

  const handleSaveProgress = async () => {
    if (!boqDetails) return;
    try {
      setSaving(true);
      // Build payload
      const corrections: any[] = [];
      boqDetails.chapters.forEach((c: any) => c.subchapters.forEach((s: any) => s.items.forEach((i: any) => {
        if (statuses[i.id] === 'confirmed') {
          const isCustom = !!customIds[i.id] && mappings[i.id] !== customIds[i.id] && statuses[i.id] === 'confirmed' && !!customIds[i.id]; // Quick check to know if it's manual

          // If the user selected the manual block, we use the custom inputs
          // Actually, statuses = 'confirmed' could have come from 'custom' or 'pending'.
          // If it came from custom, mapping didn't change but we check if we used the manual inputs
          const wasCustomEdited = customIds[i.id] && customIds[i.id].length > 0;

          corrections.push({
            v2_item_id: i.code,
            selected_v3_id: wasCustomEdited ? customIds[i.id] : mappings[i.id],
            status: 'confirmed',
            comment: comments[i.id] || '',
            custom_v3_id: wasCustomEdited ? customIds[i.id] : null
          });
        }
      })));

      if (isDemo) {
        await new Promise(res => setTimeout(res, 500));
        toast({ title: 'Modo Demo', description: `Simulación: guardadas ${corrections.length} confirmaciones.` });
        return;
      }

      const token = localStorage.getItem('token');
      await axios.post(`${API_BASE_URL}/feedback/${params.boqId}`, {
        job_id: params.boqId,
        corrections: corrections
      }, {
        headers: token ? { 'Authorization': `Bearer ${token}` } : {}
      });

      toast({ title: 'Progreso Guardado', description: `Se han guardado ${corrections.length} revisiones.` });

    } catch (err: any) {
      toast({ title: 'Error al Guardar', description: err.message, variant: 'destructive' });
    } finally {
      setSaving(false);
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'confirmed': return <Badge variant="accent">Confirmado</Badge>;
      case 'custom': return <Badge variant="destructive">Manual</Badge>;
      case 'pending': return <Badge variant="secondary">Pendiente</Badge>;
      default: return <Badge>N/A</Badge>;
    }
  };

  const formatCurrency = (value: number) => new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' }).format(value);

  if (loading || !boqDetails) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center space-y-4">
          <Loader2 className="h-12 w-12 animate-spin mx-auto text-primary" />
          <p className="text-muted-foreground">Cargando reporte de mappings...</p>
        </div>
      </div>
    );
  }

  const allChaptersDefault = boqDetails.chapters.map((c: any) => c.id);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex items-center justify-between">
        <div className='flex flex-col gap-2'>
          <h1 className="text-3xl font-bold tracking-tight">Revisión de BoQ: {boqDetails.name}</h1>
          <p className="text-muted-foreground">
            Revise, corrija y confirme los mapeos para cada item del BoQ (V3).
          </p>
        </div>
        <div>
          <Button onClick={handleSaveProgress} disabled={saving}>
            {saving ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Save className="h-4 w-4 mr-2" />}
            Guardar Progreso
          </Button>
        </div>
      </div>

      <Card>
        <CardContent className="p-4">
          <TooltipProvider>
            <Accordion type="multiple" className="w-full" defaultValue={allChaptersDefault}>
              {boqDetails.chapters.map((chapter: any) => (
                <AccordionItem value={chapter.id} key={chapter.id}>
                  <AccordionTrigger className="text-lg font-semibold hover:no-underline">
                    <div className="flex items-center gap-2">
                      <FolderOpen className="h-5 w-5 text-primary" />
                      {chapter.name}
                    </div>
                  </AccordionTrigger>
                  <AccordionContent className="pl-4">
                    <Accordion type="multiple" className="w-full" defaultValue={chapter.subchapters.map((s: any) => s.id)}>
                      {chapter.subchapters.map((subchapter: any) => (
                        <AccordionItem value={subchapter.id} key={subchapter.id} className="border-b-0">
                          <AccordionTrigger className="hover:no-underline text-base font-medium">
                            <div className="flex items-center gap-2">
                              <Folder className="h-4 w-4 text-secondary-foreground" />
                              {subchapter.name}
                            </div>
                          </AccordionTrigger>
                          <AccordionContent className="pl-6">
                            <Table>
                              <TableHeader>
                                <TableRow>
                                  <TableHead className="w-[15%]">Item (V3)</TableHead>
                                  <TableHead className="w-[20%]">Descripción</TableHead>
                                  <TableHead>Uds.</TableHead>
                                  <TableHead>Cant.</TableHead>
                                  <TableHead>P. Unit.</TableHead>
                                  <TableHead className="w-[35%]">Sugerencia Mapeo (V2)</TableHead>
                                  <TableHead className="text-right w-[15%]">Acciones</TableHead>
                                </TableRow>
                              </TableHeader>
                              <TableBody>
                                {subchapter.items.map((item: any) => {
                                  const isConfirmed = statuses[item.id] === 'confirmed';
                                  const isCustom = statuses[item.id] === 'custom';

                                  // Determinar el valor a mostrar si está confirmado manual
                                  const resolvedV3Id = customIds[item.id] && customIds[item.id].length > 0 ? customIds[item.id] : mappings[item.id];

                                  return (
                                    <TableRow key={item.id}>
                                      <TableCell className="font-mono text-xs">{item.code}</TableCell>
                                      <TableCell className="text-xs">{item.description}</TableCell>
                                      <TableCell className="text-center">{item.unit}</TableCell>
                                      <TableCell className="text-right">{item.quantity}</TableCell>
                                      <TableCell className="text-right">{formatCurrency(item.unit_price)}</TableCell>
                                      <TableCell>
                                        {isConfirmed ? (
                                          <div className="flex items-center gap-2">
                                            <span className="font-mono text-xs font-semibold">{resolvedV3Id}</span>
                                            {getStatusBadge('confirmed')}
                                            {comments[item.id] && (
                                              <Tooltip>
                                                <TooltipTrigger><Info className="h-3 w-3 text-muted-foreground" /></TooltipTrigger>
                                                <TooltipContent><p>{comments[item.id]}</p></TooltipContent>
                                              </Tooltip>
                                            )}
                                          </div>
                                        ) : isCustom ? (
                                          <div className="space-y-2 p-3 bg-red-500/5 border border-red-500/20 rounded-md">
                                            <div className="flex items-center justify-between">
                                              <p className="text-xs font-bold text-destructive">Mapeo Manual Múltiple / Rechazo</p>
                                              <Button variant="ghost" size="sm" className="h-6 w-6 p-0" onClick={() => handleEdit(item.id)}><XCircle className="h-4 w-4" /></Button>
                                            </div>
                                            <Input
                                              value={customIds[item.id] || ''}
                                              onChange={(e) => setCustomIds(prev => ({ ...prev, [item.id]: e.target.value }))}
                                              placeholder="Código Correcto (V3)"
                                              className="h-8 text-xs font-mono"
                                            />
                                            <Textarea
                                              value={comments[item.id] || ''}
                                              onChange={(e) => setComments(prev => ({ ...prev, [item.id]: e.target.value }))}
                                              placeholder="Comentarios o reglas para el RAG AI..."
                                              className="text-xs min-h-[60px]"
                                            />
                                          </div>
                                        ) : (
                                          <div className="flex flex-col gap-2">
                                            <Select
                                              value={mappings[item.id]}
                                              onValueChange={(value) => handleMappingChange(item.id, value)}
                                            >
                                              <SelectTrigger>
                                                <SelectValue placeholder="Seleccione un mapeo" />
                                              </SelectTrigger>
                                              <SelectContent>
                                                {item.suggestions.map((suggestion: any) => (
                                                  <SelectItem key={suggestion.v2_item_id} value={suggestion.v2_item_id}>
                                                    <div className="flex items-center justify-between w-full">
                                                      <div className="flex-1 overflow-hidden">
                                                        <p className="font-mono text-xs truncate">{suggestion.v2_item_id}</p>
                                                        <p className="text-xs text-muted-foreground truncate">{suggestion.v2_description}</p>
                                                      </div>
                                                      <Tooltip delayDuration={200}>
                                                        <TooltipTrigger asChild>
                                                          <Button variant="ghost" size="icon" className="h-7 w-7 shrink-0" onClick={(e) => e.stopPropagation()}>
                                                            <Info className="h-4 w-4" />
                                                          </Button>
                                                        </TooltipTrigger>
                                                        <TooltipContent className="max-w-md p-4 bg-popover shadow-xl border">
                                                          <div className="space-y-3">
                                                            <div className="flex justify-between items-start">
                                                              <h4 className="font-bold text-primary text-sm">{suggestion.v2_item_id}</h4>
                                                              <Badge variant="accent">Score: {(suggestion.score * 100).toFixed(1)}%</Badge>
                                                            </div>
                                                            <p className="text-xs leading-relaxed">{suggestion.v2_description}</p>
                                                            <div className="grid grid-cols-2 gap-2 text-[10px] text-muted-foreground">
                                                              <div><span className="font-semibold">Unidad:</span> {suggestion.v2_unit}</div>
                                                            </div>
                                                            <Separator />
                                                            <div className="space-y-1">
                                                              <p className="font-semibold text-[10px] uppercase tracking-wider text-muted-foreground">Razonamiento AI</p>
                                                              <p className="text-[11px] italic">"{suggestion.reasoning}"</p>
                                                            </div>
                                                          </div>
                                                        </TooltipContent>
                                                      </Tooltip>
                                                    </div>
                                                  </SelectItem>
                                                ))}
                                              </SelectContent>
                                            </Select>
                                            {(() => {
                                              const selectedSuggestion = item.suggestions.find((s: any) => s.v2_item_id === mappings[item.id]);
                                              if (selectedSuggestion) {
                                                return (
                                                  <div className="p-3 text-xs border rounded-md bg-muted/30 space-y-3">
                                                    <div>
                                                      <p className="font-semibold text-muted-foreground mb-1">Opción Seleccionada:</p>
                                                      <p className="font-mono font-bold text-primary text-sm">{selectedSuggestion.v2_item_id}</p>
                                                      <p className="text-muted-foreground truncate">{selectedSuggestion.v2_description}</p>
                                                    </div>
                                                    <Separator />
                                                    <div className="space-y-2">
                                                      <div className="flex items-center gap-2 text-primary">
                                                        <Layers className="h-3 w-3" />
                                                        <p className="font-bold uppercase tracking-tighter text-[10px]">Contexto de Estructura (V2)</p>
                                                      </div>
                                                      <div className="space-y-1.5 border-l-2 border-primary/20 pl-2">
                                                        {selectedSuggestion.neighbors?.map((neighbor: any, idx: number) => (
                                                          <div key={idx} className="opacity-70 group hover:opacity-100 transition-opacity">
                                                            <p className="font-mono text-[10px] text-primary/60">{neighbor.id}</p>
                                                            <p className="text-[11px] truncate">{neighbor.desc}</p>
                                                            {idx === 0 && <div className="h-2 w-px bg-primary/30 my-0.5 ml-1" />}
                                                          </div>
                                                        ))}
                                                      </div>
                                                    </div>
                                                    <div className="pt-2">
                                                      <p className="text-[10px] text-muted-foreground italic"><span className="font-medium">Confianza:</span> {(selectedSuggestion.score * 100).toFixed(1)}%</p>
                                                    </div>
                                                  </div>
                                                )
                                              }
                                              return null;
                                            })()}

                                            <div className="flex justify-end mt-1">
                                              <Button variant="link" size="sm" className="h-auto p-0 text-xs text-muted-foreground hover:text-destructive" onClick={() => handleCustomReject(item.id)}>
                                                Incorecto / Ingreso Manual
                                              </Button>
                                            </div>
                                          </div>
                                        )}
                                      </TableCell>
                                      <TableCell className="text-right align-top">
                                        {isConfirmed ? (
                                          <Button variant="outline" size="sm" onClick={() => handleEdit(item.id)}>
                                            <Edit className="mr-2 h-4 w-4" /> Editar
                                          </Button>
                                        ) : isCustom ? (
                                          <Button size="sm" onClick={() => handleConfirmCustom(item)} variant="default">
                                            <Check className="mr-2 h-4 w-4" /> Validar
                                          </Button>
                                        ) : (
                                          <Button size="sm" onClick={() => handleConfirm(item)}>
                                            <Check className="mr-2 h-4 w-4" /> Confirmar
                                          </Button>
                                        )}
                                      </TableCell>
                                    </TableRow>
                                  )
                                })}
                              </TableBody>
                            </Table>
                          </AccordionContent>
                        </AccordionItem>
                      ))}
                    </Accordion>
                  </AccordionContent>
                </AccordionItem>
              ))}
            </Accordion>
          </TooltipProvider>
        </CardContent>
      </Card>
    </div>
  );
}
