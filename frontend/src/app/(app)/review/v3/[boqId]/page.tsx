'use client';

import React, { useState, useEffect, useMemo } from 'react';
import { useDataMode } from '@/contexts/data-mode-context';
import { getJobReportConfig, API_BASE_URL, updateJobTitle, reprocessJob, getJobStatus, getJobResult } from '@/lib/api';
import { mockMappingReport } from '@/lib/mock-data';
import axios from 'axios';
import { JobHierarchy } from '@/components/boq/JobHierarchy';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuSeparator, DropdownMenuTrigger } from '@/components/ui/dropdown-menu';
import { Separator } from '@/components/ui/separator';
import { Loader2, Save, Check, XCircle, CornerDownRight, CheckCircle, Pencil, RefreshCw, FileText, FileSpreadsheet, Database, Download } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';
import { cn } from '@/lib/utils';
import { ItemMapping } from '@/types/job';

export default function BoQDetailPage({ params }: { params: Promise<{ boqId: string }> }) {
  const { toast } = useToast();
  const { isDemo } = useDataMode();
  const resolvedParams = React.use(params) as { boqId: string };
  const boqId = resolvedParams.boqId;

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [isReprocessing, setIsReprocessing] = useState(false);
  const [reprocessStatus, setReprocessStatus] = useState<string>('');
  const [report, setReport] = useState<any>(null);

  const [isEditingTitle, setIsEditingTitle] = useState(false);
  const [editedTitle, setEditedTitle] = useState("");
  const [errorText, setErrorText] = useState<string>("");

  const [selectedItemUid, setSelectedItemUid] = useState<string | null>(null);

  const [mappings, setMappings] = useState<Record<string, Array<{ v3_id: string, qty: string }>>>({});
  const [statuses, setStatuses] = useState<Record<string, 'confirmed' | 'pending' | 'custom'>>({});
  const [comments, setComments] = useState<Record<string, string>>({});
  const [customIds, setCustomIds] = useState<Record<string, string>>({});

  const pollingTimeoutRef = React.useRef<number>(Date.now());
  const lastProgressMsgRef = React.useRef<string>('');

  // Polling for reprocessing status
  useEffect(() => {
    let intervalId: NodeJS.Timeout;

    const checkStatus = async () => {
      if (isDemo) return;
      try {
        const job = await getJobStatus(boqId);
        if (job.status === 'PROCESSING') {
          if (!isReprocessing) {
            pollingTimeoutRef.current = Date.now();
          }
          setIsReprocessing(true);

          const currentMsg = job.progress_msg || 'Procesando...';
          if (lastProgressMsgRef.current !== currentMsg) {
            lastProgressMsgRef.current = currentMsg;
            pollingTimeoutRef.current = Date.now(); // Reset timeout on actual progress
          }

          setReprocessStatus(currentMsg);

          // Timeout check (5 minutes = 300,000 ms)
          if (Date.now() - pollingTimeoutRef.current > 300000) {
            setIsReprocessing(false);
            toast({ title: 'Tiempo de espera agotado', description: 'El proceso parece haberse atascado sin emitir progreso. Por favor recargue más tarde.', variant: 'destructive' });
            if (intervalId) clearInterval(intervalId);
          }
        } else if (isReprocessing && (job.status === 'COMPLETED' || job.status === 'FAILED')) {
          setIsReprocessing(false);
          if (job.status === 'FAILED') {
            toast({ title: 'Error en reprocesamiento', description: job.error, variant: 'destructive' });
          } else {
            toast({ title: 'Reprocesamiento completado', description: 'Recargando datos...' });
            window.location.reload();
          }
        }
      } catch (err) {
        console.error("Error polling status:", err);
      }
    };

    if (isReprocessing) {
      intervalId = setInterval(checkStatus, 3000);
    } else {
      // Check once on mount
      checkStatus();
    }

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [boqId, isReprocessing, isDemo, toast]);

  const handleReprocess = async (action: 'v2' | 'v3' | 'mapping' | 'excel') => {
    const confirmMsg = "Esta acción sobreescribirá el trabajo actual. ¿Deseas continuar?";
    if (!window.confirm(confirmMsg)) return;

    try {
      setIsReprocessing(true);
      setReprocessStatus('Iniciando...');
      await reprocessJob(boqId, action);
    } catch (err: any) {
      setIsReprocessing(false);
      toast({ title: 'Error', description: err.response?.data?.detail || err.message, variant: 'destructive' });
    }
  };

  useEffect(() => {
    async function loadData() {
      try {
        setLoading(true);
        let data = isDemo ? JSON.parse(JSON.stringify(mockMappingReport)) : await getJobReportConfig(boqId);

        // Ensure each mapping has a unique id because identical v2_item_id might appear
        const mappedData = data.mappings.map((m: any, idx: number) => ({
          ...m,
          _uid: `${m.v2_item_id || 'item'}-${idx}-${crypto.randomUUID()}`
        }));
        data.mappings = mappedData;

        setReport(data);
        setEditedTitle(data.project_title || '');

        const initialMappings: Record<string, Array<{ v3_id: string, qty: string }>> = {};
        const initialStatuses: Record<string, 'confirmed' | 'pending' | 'custom'> = {};

        mappedData.forEach((i: any) => {
          // Do not map any suggestion by default according to user request
          initialMappings[i._uid] = [];
          initialStatuses[i._uid] = 'pending';
        });

        setMappings(initialMappings);
        setStatuses(initialStatuses);

        if (mappedData.length > 0) {
          setSelectedItemUid(mappedData[0]._uid);
        }

      } catch (err: any) {
        console.error(err);
        toast({ title: 'Error', variant: 'destructive', description: err.message || 'No se pudo cargar el BoQ' });
        setErrorText(err.message || 'No se pudo cargar el reporte de mappings. Es posible que el procesamiento haya fallado al extraer los datos o generar la plantilla.');
      } finally {
        setLoading(false);
      }
    }
    loadData();
  }, [boqId, isDemo, toast]);

  const selectedItem = useMemo(() => {
    if (!report || !selectedItemUid) return null;
    return report.mappings.find((m: any) => m._uid === selectedItemUid);
  }, [report, selectedItemUid]);

  // Derived state for the UI to understand current effective grouping
  const currentGroupId = useMemo(() => {
    if (!selectedItem) return null;
    const m = mappings[selectedItem._uid];
    if (m && m.length > 0) return m.map(x => x.v3_id).join(' + ');
    const dests = selectedItem.best_match_destinations;
    if (dests && dests.length > 0) return dests.map((d: any) => d.v3_id).join(' + ');
    return selectedItem.best_match_v3_id || null;
  }, [selectedItem, mappings]);

  const progressStats = useMemo(() => {
    if (!report) return { pending: 0, confirmed: 0, custom: 0, total: 0 };
    const total = report.mappings.length;
    let confirmed = 0;
    let custom = 0;
    let pending = 0;

    Object.values(statuses).forEach(status => {
      if (status === 'confirmed') confirmed++;
      else if (status === 'custom') custom++;
      else pending++;
    });

    return { pending, confirmed, custom, total };
  }, [report, statuses]);

  const handleSaveProgress = async () => {
    if (!report) return;
    try {
      setSaving(true);
      const corrections: any[] = [];

      report.mappings.forEach((i: any) => {
        const uid = i._uid;
        if (statuses[uid] === 'confirmed') {
          // Check if custom mode was selected previously and saved
          const wasCustomEdited = customIds[uid] && customIds[uid].length > 0;

          let destinations = [];
          if (wasCustomEdited) {
            // Custom ID splits by ';' if any
            const customList = customIds[uid].split(';').map(x => x.trim()).filter(x => x);
            destinations = customList.map(id => ({ v3_id: id, assigned_absolute_quantity: null }));
          } else {
            const parseQty = (val: string) => {
              if (!val) return null;
              const parsed = parseFloat(val.replace(',', '.'));
              if (isNaN(parsed)) return 0;
              return Math.max(0, parsed);
            };

            destinations = (mappings[uid] || []).map(m => ({
              v3_id: m.v3_id,
              assigned_absolute_quantity: m.qty === '' ? null : parseQty(m.qty)
            }));
          }

          corrections.push({
            v2_item_id: i.v2_item_id,
            selected_destinations: destinations,
            status: 'confirmed',
            comment: comments[uid] || ''
          });
        }
      });

      if (corrections.length === 0) {
        toast({ title: 'Atención', description: 'No hay items confirmados para guardar.' });
        return;
      }

      if (isDemo) {
        await new Promise(res => setTimeout(res, 500));
        toast({ title: 'Modo Demo', description: `Simulación: guardadas ${corrections.length} confirmaciones.` });
        return;
      }

      const token = localStorage.getItem('token');
      await axios.post(`${API_BASE_URL}/feedback/${boqId}`, {
        job_id: boqId,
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

  const handleDownload = async () => {
    try {
      toast({ title: 'Descargando...', description: 'Preparando archivo Excel...' });
      const blob = await getJobResult(boqId);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.style.display = 'none';
      a.href = url;
      a.download = report?.project_title ? `Limpio_${report.project_title.replace(/\s+/g, '_')}.xlsx` : `BoQ_Result_${boqId}.xlsx`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
    } catch (err: any) {
      toast({ title: 'Error de descarga', description: err.response?.data?.detail || 'No se pudo generar o descargar el archivo Excel actual. Revisa que el trabajo no haya fallado.', variant: 'destructive' });
    }
  };

  if (isReprocessing) {
    return (
      <div className="flex flex-col items-center justify-center min-h-[60vh] gap-4">
        <Loader2 className="h-12 w-12 animate-spin mx-auto text-primary" />
        <h2 className="text-xl font-semibold">Reprocesando Trabajo</h2>
        <p className="text-muted-foreground">{reprocessStatus}</p>
      </div>
    );
  }

  if (!loading && errorText) {
    return (
      <div className="flex items-center justify-center min-h-[60vh] p-4">
        <div className="flex flex-col items-center justify-center gap-6 max-w-lg mx-auto text-center bg-white p-8 rounded-xl border border-red-100 shadow-sm">
          <XCircle className="h-16 w-16 text-destructive mb-2" />
          <h2 className="text-2xl font-bold text-slate-800">Error al Cargar Resultados</h2>
          <p className="text-muted-foreground">{errorText}</p>
          <Separator className="w-full my-2" />
          <div className="flex flex-col sm:flex-row gap-3 w-full">
            <Button variant="outline" className="flex-1" onClick={() => window.location.reload()}>
              <RefreshCw className="h-4 w-4 mr-2" /> Reintentar
            </Button>
            <Button onClick={handleDownload} className="flex-1 bg-slate-800 hover:bg-slate-900">
              <Download className="h-4 w-4 mr-2" /> Ver Excel Parcial
            </Button>
          </div>
          <p className="text-xs text-slate-400 mt-2">Puedes tratar de descargar la versión parcial del Excel incluso si el mapeo falló, o revisar los logs del servidor.</p>
        </div>
      </div>
    );
  }

  if (loading || !report) {
    return (
      <div className="flex items-center justify-center min-h-[60vh]">
        <div className="text-center space-y-4">
          <Loader2 className="h-12 w-12 animate-spin mx-auto text-primary" />
          <p className="text-muted-foreground">Cargando reporte de mappings...</p>
        </div>
      </div>
    );
  }

  // Right Panel Rendering
  const renderDetailPanel = () => {
    if (!selectedItem) return <div className="text-muted-foreground h-full flex items-center justify-center">Selecciona un ítem de la izquierda para ver detalles</div>;

    const uid = selectedItem._uid;
    const isConfirmed = statuses[uid] === 'confirmed';
    const isCustom = statuses[uid] === 'custom';

    return (
      <div className="flex flex-col h-full gap-4 relative">
        <Card className="border-l-4 border-l-blue-500 shrink-0 w-full overflow-hidden">
          <CardHeader className="py-3 bg-slate-50 w-full flex flex-col gap-1">
            <div className="flex justify-between items-start">
              <CardTitle className="text-sm font-mono text-muted-foreground break-all">
                {selectedItem.v2_item_id}
              </CardTitle>
              {currentGroupId && (
                <Badge variant="outline" className="text-[10px] bg-white border-blue-200 text-blue-700">
                  Grupo Actual: {currentGroupId}
                </Badge>
              )}
            </div>
            <div className="text-lg font-semibold whitespace-normal break-words leading-tight">{selectedItem.v2_description}</div>
          </CardHeader>
          <CardContent className="pt-4 flex flex-col gap-3 text-sm">
            <div className="grid grid-cols-3 gap-4">
              <div>
                <span className="text-muted-foreground block text-xs">Unidad</span>
                <span className="font-medium">{selectedItem.v2_full_item?.unit || "-"}</span>
              </div>
              <div>
                <span className="text-muted-foreground block text-xs">Cantidad</span>
                <span className="font-medium">{selectedItem.v2_full_item?.quantity || "-"}</span>
              </div>
              <div>
                <span className="text-muted-foreground block text-xs">Precio Unit.</span>
                <span className="font-medium">{selectedItem.v2_full_item?.unit_price || "-"}</span>
              </div>
            </div>
            {selectedItem.v2_full_item?.characteristics && selectedItem.v2_full_item.characteristics.length > 0 && (
              <div className="bg-slate-50 p-2 rounded text-xs border border-slate-200">
                <span className="font-bold text-slate-700 block mb-1">Características:</span>
                <ul className="list-disc pl-4 space-y-0.5 text-slate-600">
                  {selectedItem.v2_full_item.characteristics.map((char: string, idx: number) => (
                    <li key={idx}>{char}</li>
                  ))}
                </ul>
              </div>
            )}
            {selectedItem.v2_full_item?.notes && (
              <div className="bg-yellow-50 p-2 rounded text-xs border border-yellow-200 w-full overflow-hidden">
                <span className="font-bold text-yellow-800">Nota:</span> <span className="text-yellow-700 whitespace-normal break-words">{selectedItem.v2_full_item.notes}</span>
              </div>
            )}
          </CardContent>
        </Card>

        <Separator className="shrink-0" />

        <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between shrink-0 gap-2">
          <h3 className="font-semibold text-lg break-words w-full">Candidatos V3 (Maestro)</h3>
          <Badge variant="outline" className="shrink-0">
            {selectedItem.historical_match_used ? "Match Histórico" : "Sugerencia IA"}
          </Badge>
        </div>

        <div className="flex-1 overflow-y-auto overflow-x-hidden space-y-4 pr-2 pb-8 w-full">
          {isCustom ? (
            <div className="space-y-4 p-4 bg-red-50/50 border border-red-500/20 rounded-md">
              <div className="flex items-center justify-between">
                <h4 className="font-bold text-destructive">Ingreso Manual / Regla Múltiple</h4>
                <Button variant="ghost" size="sm" onClick={() => {
                  setStatuses(p => ({ ...p, [uid]: 'pending' }));
                  setCustomIds(p => ({ ...p, [uid]: '' })); // Clear custom id on cancel
                }}><XCircle className="h-4 w-4 mr-2" /> Cancelar</Button>
              </div>
              <p className="text-sm text-muted-foreground whitespace-normal break-words">Especifique el código correcto para este elemento. Este ingreso alimentará al sistema RAG para el futuro.</p>
              <div className="space-y-2">
                <Label>Código V3 Correcto</Label>
                <Input
                  value={customIds[uid] || ''}
                  onChange={(e) => setCustomIds(p => ({ ...p, [uid]: e.target.value }))}
                  placeholder="Ej: W.CON.001"
                  className="font-mono bg-white w-full"
                />
              </div>
              <div className="space-y-2 flex flex-col w-full">
                <Label>Comentario RAG / Razón</Label>
                <Textarea
                  value={comments[uid] || ''}
                  onChange={(e) => setComments(p => ({ ...p, [uid]: e.target.value }))}
                  placeholder="Especifique una regla general si este mapeo se aplica a múltiples elementos..."
                  className="min-h-[100px] bg-white text-sm w-full outline-none break-words"
                />
              </div>
            </div>
          ) : (
            <div className="w-full flex flex-col gap-3 overflow-x-hidden">
              {(selectedItem.top_5_suggestions || []).map((sug: any, idx: number) => {
                const suggId = sug.v3_item_id || sug.id || `unknown-${idx}`;
                const desc = sug.v3_description || sug.description;
                const confidence = (sug.score * 100).toFixed(0);
                const isHighConfidence = sug.score > 0.85;

                const currentSelection = (mappings[uid] || []).find((m: any) => m.v3_id === suggId);
                const isSelected = !!currentSelection;

                return (
                  <div key={`${suggId}-${idx}`}
                    className={cn(
                      "flex flex-col space-y-0 rounded-md border p-4 mb-3 transition-colors",
                      isSelected ? "border-primary bg-primary/5 ring-1 ring-primary" : "bg-card hover:bg-accent/50 cursor-pointer",
                      isConfirmed && !isSelected ? "opacity-50 grayscale cursor-default" : ""
                    )}
                  >
                    <div
                      className="flex items-start space-x-3 w-full"
                      onClick={() => {
                        if (isConfirmed) return;
                        setMappings(p => {
                          const existing = p[uid] || [];
                          if (!isSelected) {
                            return { ...p, [uid]: [...existing, { v3_id: suggId, qty: '' }] };
                          } else {
                            return { ...p, [uid]: existing.filter((x: any) => x.v3_id !== suggId) };
                          }
                        });
                        setStatuses(p => ({ ...p, [uid]: 'pending' }));
                      }}
                    >
                      <Checkbox
                        checked={isSelected}
                        disabled={isConfirmed}
                        id={`${uid}-${suggId}-${idx}`}
                        className="mt-1"
                      />
                      <div className="flex-1 space-y-3 min-w-0 w-full">
                        <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-2">
                          <p className="text-sm font-mono font-bold text-slate-800 break-all">{suggId}</p>
                          <Badge variant={isHighConfidence ? "default" : "secondary"} className="shrink-0 self-start">{confidence}% Confianza</Badge>
                        </div>
                        <p className="text-sm font-medium leading-relaxed whitespace-normal break-words">{desc}</p>

                        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs bg-white/50 p-3 rounded border border-slate-100">
                          <div className="flex flex-col"><span className="text-muted-foreground mb-0.5">Unidad:</span> <span className="font-semibold break-all">{sug.v3_full_item?.unit || sug.unit || '-'}</span></div>
                          <div className="flex flex-col"><span className="text-muted-foreground mb-0.5">Cantidad:</span> <span className="font-semibold break-words whitespace-normal leading-tight">{sug.v3_full_item?.quantity || sug.quantity || '-'}</span></div>
                          <div className="flex flex-col"><span className="text-muted-foreground mb-0.5">Precio Unit.:</span> <span className="font-semibold break-all whitespace-normal leading-tight">{sug.v3_full_item?.unit_price || sug.unit_price || '-'}</span></div>
                        </div>

                        {/* Characteristics and Notes */}
                        {sug.v3_full_item?.characteristics && sug.v3_full_item.characteristics.length > 0 && (
                          <div className="text-xs text-slate-600 bg-slate-50 p-3 rounded border border-slate-200 w-full">
                            <span className="font-bold text-slate-700 block mb-2">Características:</span>
                            <ul className="list-disc pl-5 space-y-1">
                              {sug.v3_full_item.characteristics.map((char: string, idx: number) => (
                                <li key={idx} className="break-words whitespace-normal leading-relaxed">{char}</li>
                              ))}
                            </ul>
                          </div>
                        )}
                        {sug.v3_full_item?.notes && (
                          <div className="text-xs text-yellow-700 bg-yellow-50 p-3 rounded border border-yellow-200">
                            <span className="font-bold text-yellow-800 block mb-1">Nota:</span>
                            <p className="whitespace-normal break-words leading-relaxed">{sug.v3_full_item.notes}</p>
                          </div>
                        )}

                        <div className="text-xs text-muted-foreground bg-blue-50/50 p-3 rounded border border-blue-100">
                          <span className="font-semibold text-blue-700 block mb-1">Razonamiento IA:</span>
                          <p className="whitespace-normal break-words leading-relaxed">{sug.reasoning}</p>
                        </div>

                        {(sug.prev_item || sug.next_item) && (
                          <div className="text-xs text-muted-foreground bg-slate-50 p-3 rounded border border-slate-200 flex flex-col gap-2">
                            <span className="font-semibold text-slate-700 flex items-center gap-2">
                              <CornerDownRight className="h-4 w-4 text-slate-400 shrink-0" />
                              Contexto Estructural de Origen (V2)
                            </span>
                            {sug.prev_item && (
                              <div className="flex flex-col sm:flex-row sm:items-start gap-2 border-l-2 border-slate-300 pl-3 ml-2">
                                <span className="font-mono text-[10px] bg-slate-200 px-1.5 py-0.5 rounded text-slate-700 shrink-0 self-start mt-0.5">Anterior</span>
                                <span className="whitespace-normal break-words leading-relaxed min-w-0 flex-1"><span className="font-semibold break-all">{sug.prev_item.id}:</span> {sug.prev_item.description}</span>
                              </div>
                            )}
                            {sug.next_item && (
                              <div className="flex flex-col sm:flex-row sm:items-start gap-2 border-l-2 border-slate-300 pl-3 ml-2">
                                <span className="font-mono text-[10px] bg-slate-200 px-1.5 py-0.5 rounded text-slate-700 shrink-0 self-start mt-0.5">Siguiente</span>
                                <span className="whitespace-normal break-words leading-relaxed min-w-0 flex-1"><span className="font-semibold break-all">{sug.next_item.id}:</span> {sug.next_item.description}</span>
                              </div>
                            )}
                          </div>
                        )}
                      </div>
                    </div>

                    {/* ABSOLUTE QUANTITY GATEKEEPER */}
                    {isSelected && (
                      <div className="mt-4 pt-4 border-t border-primary/20 bg-white p-3 rounded shadow-sm w-full ml-0 sm:ml-8" onClick={e => e.stopPropagation()}>
                        <Label className="text-xs mb-1 block font-semibold text-primary">Cantidad Absoluta Asignada (Aporte al Total Origen: {selectedItem.v2_full_item?.quantity || '-'})</Label>
                        <Input
                          type="number"
                          disabled={isConfirmed}
                          value={currentSelection?.qty || ''}
                          onChange={(e) => {
                            const val = e.target.value;
                            setMappings(p => {
                              const existing = p[uid] || [];
                              return {
                                ...p,
                                [uid]: existing.map((x: any) => x.v3_id === suggId ? { ...x, qty: val } : x)
                              }
                            });
                          }}
                          placeholder="Ej: 50"
                          className="h-8 text-sm mt-1"
                        />
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}
        </div>

        {/* Actions footer */}
        <div className="shrink-0 pt-4 border-t sticky bottom-0 bg-background flex flex-col gap-2">
          {!isCustom && !isConfirmed && (
            <Button variant="link" size="sm" className="h-auto p-0 text-xs text-muted-foreground hover:text-destructive self-end mb-2" onClick={() => setStatuses(p => ({ ...p, [uid]: 'custom' }))}>
              Ninguna es correcta (Ingreso Manual)
            </Button>
          )}

          {isConfirmed ? (
            <div className="flex gap-2 w-full">
              <div className="flex-1 flex items-center justify-center gap-2 bg-green-50 text-green-700 border border-green-200 rounded-md font-medium text-sm">
                <CheckCircle className="h-5 w-5" /> Mapeo Confirmado
              </div>
              <Button variant="outline" onClick={() => setStatuses(p => ({ ...p, [uid]: 'pending' }))}>Editar</Button>
            </div>
          ) : isCustom ? (
            <Button
              key="custom-validate"
              size="lg"
              className="w-full"
              onClick={() => {
                if (!customIds[uid]) {
                  toast({ title: 'Error', description: 'Debe ingresar un código V3', variant: 'destructive' });
                  return;
                }
                setStatuses(p => ({ ...p, [uid]: 'confirmed' }));
                toast({ title: 'Corrección Guardada', description: `Item mapeado manualmente a ${customIds[uid]}.` });
              }}
            >
              <Check className="mr-2 h-5 w-5" /> Validar Manual
            </Button>
          ) : (
            <Button
              key="confirm-selection"
              size="lg"
              className="w-full"
              disabled={!mappings[uid] || mappings[uid].length === 0}
              onClick={() => {
                const missingQty = mappings[uid].some(m => !m.qty || m.qty === "0" || m.qty === "");
                if (missingQty) {
                  const confirmMsg = "Has seleccionado sugerencias sin indicar una cantidad específica.\nAsegúrate de repartir las cantidades correctamente.\n\nAl continuar sin cantidad, se asignará el 100% de la cantidad original.\n\n¿Deseas confirmar de todos modos?";
                  if (!window.confirm(confirmMsg)) return;
                }
                setStatuses(p => ({ ...p, [uid]: 'confirmed' }));
                toast({ title: 'Mapeo Confirmado', description: `Item mapeado a ${mappings[uid].map(m => m.v3_id).join(', ')}.` });
              }}>
              <Check className="mr-2 h-5 w-5" /> Confirmar Selección
            </Button>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="flex flex-col min-h-screen gap-4 p-4 overflow-visible">
      {/* Header and Progress Bar */}
      <div className="flex flex-col gap-4 shrink-0 bg-white p-4 rounded-lg shadow-sm border border-slate-100">
        <div className="flex items-center justify-between">
          <div className='flex flex-col w-full max-w-2xl'>
            <div className="flex items-center gap-3">
              {isEditingTitle ? (
                <div className="flex items-center gap-2 w-full">
                  <Input
                    value={editedTitle}
                    onChange={(e) => setEditedTitle(e.target.value)}
                    className="text-2xl font-bold h-10 w-full"
                    autoFocus
                    onKeyDown={async (e) => {
                      if (e.key === 'Enter') {
                        if (editedTitle.trim()) {
                          try {
                            await updateJobTitle(boqId, editedTitle.trim());
                            setReport({ ...report, project_title: editedTitle.trim() });
                            setIsEditingTitle(false);
                            toast({ title: "Título actualizado", description: "El nombre del proyecto ha sido modificado." });
                          } catch (error) {
                            toast({ title: "Error", description: "No se pudo actualizar el título", variant: "destructive" });
                          }
                        }
                      } else if (e.key === 'Escape') {
                        setIsEditingTitle(false);
                        setEditedTitle(report.project_title || "");
                      }
                    }}
                  />
                  <Button size="sm" onClick={async () => {
                    if (editedTitle.trim()) {
                      try {
                        await updateJobTitle(boqId, editedTitle.trim());
                        setReport({ ...report, project_title: editedTitle.trim() });
                        setIsEditingTitle(false);
                        toast({ title: "Título actualizado", description: "El nombre del proyecto ha sido modificado." });
                      } catch (error) {
                        toast({ title: "Error", description: "No se pudo actualizar el título", variant: "destructive" });
                      }
                    }
                  }}><Check className="h-4 w-4" /></Button>
                  <Button size="sm" variant="outline" onClick={() => {
                    setIsEditingTitle(false);
                    setEditedTitle(report.project_title || "");
                  }}><XCircle className="h-4 w-4" /></Button>
                </div>
              ) : (
                <>
                  <h1 className="text-3xl font-bold tracking-tight truncate" title={report.project_title || ""}>
                    Revisión de BoQ: {report.project_title || "Proyecto sin título"}
                  </h1>
                  <Button variant="ghost" size="icon" onClick={() => {
                    setEditedTitle(report.project_title || "");
                    setIsEditingTitle(true);
                  }}>
                    <Pencil className="h-4 w-4 text-muted-foreground" />
                  </Button>
                </>
              )}
            </div>
            <p className="text-muted-foreground mt-1">
              Revise, corrija y confirme los mapeos para cada item del BoQ.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Button variant="secondary" onClick={handleDownload} disabled={saving} className="bg-slate-100 hover:bg-slate-200 text-slate-700">
              <Download className="h-4 w-4 mr-2" />
              Descargar Excel
            </Button>
            <DropdownMenu>
              <DropdownMenuTrigger asChild>
                <Button variant="outline" disabled={saving}>
                  <RefreshCw className="h-4 w-4 mr-2" />
                  Reprocesar
                </Button>
              </DropdownMenuTrigger>
              <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel>Opciones de Reproceso</DropdownMenuLabel>
                <DropdownMenuSeparator />
                <DropdownMenuItem onClick={() => handleReprocess('v2')} className="cursor-pointer">
                  <FileText className="h-4 w-4 mr-2" />
                  Re-extraer V2 (Legacy)
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => handleReprocess('v3')} className="cursor-pointer">
                  <FileSpreadsheet className="h-4 w-4 mr-2" />
                  Re-extraer V3 (Maestro)
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => handleReprocess('mapping')} className="cursor-pointer">
                  <Database className="h-4 w-4 mr-2" />
                  Re-calcular Mapeo y RAG
                </DropdownMenuItem>
                <DropdownMenuItem onClick={() => handleReprocess('excel')} className="cursor-pointer">
                  <FileSpreadsheet className="h-4 w-4 mr-2" />
                  Regenerar Excel
                </DropdownMenuItem>
              </DropdownMenuContent>
            </DropdownMenu>
            <Button onClick={handleSaveProgress} disabled={saving}>
              {saving ? <Loader2 className="h-4 w-4 mr-2 animate-spin" /> : <Save className="h-4 w-4 mr-2" />}
              Guardar Progreso
            </Button>
          </div>
        </div>

        {/* Progress Display */}
        {progressStats.total > 0 && (
          <div className="space-y-2">
            <div className="flex justify-between text-sm font-medium">
              <span>Progreso de Revisión ({progressStats.confirmed + progressStats.custom} / {progressStats.total})</span>
              <span>{Math.round(((progressStats.confirmed + progressStats.custom) / progressStats.total) * 100)}%</span>
            </div>

            <div className="w-full h-3 rounded-full flex overflow-hidden bg-slate-100">
              <div className="h-full bg-green-500 transition-all" style={{ width: `${(progressStats.confirmed / progressStats.total) * 100}%` }} title={`Confirmados: ${progressStats.confirmed}`} />
              <div className="h-full bg-blue-500 transition-all" style={{ width: `${(progressStats.custom / progressStats.total) * 100}%` }} title={`Manuales: ${progressStats.custom}`} />
              <div className="h-full bg-slate-300 transition-all" style={{ width: `${(progressStats.pending / progressStats.total) * 100}%` }} title={`Pendientes: ${progressStats.pending}`} />
            </div>

            <div className="flex gap-4 text-xs text-muted-foreground mt-1">
              <div className="flex items-center gap-1"><div className="w-2 h-2 rounded-full bg-green-500" /> Confirmados</div>
              <div className="flex items-center gap-1"><div className="w-2 h-2 rounded-full bg-blue-500" /> Reglas Manuales</div>
              <div className="flex items-center gap-1"><div className="w-2 h-2 rounded-full bg-slate-300" /> Pendientes</div>
            </div>
          </div>
        )}
      </div>

      <div className="flex flex-1 gap-4 items-start">
        {/* Left: Hierarchy Tree - Make it sticky */}
        <Card className="w-[30%] min-w-[300px] flex flex-col overflow-hidden sticky top-4" style={{ height: 'calc(100vh - 2rem)' }}>
          <div className="p-3 border-b bg-slate-50 font-medium text-sm flex justify-between items-center shrink-0">
            <span>Estructura del Presupuesto</span>
            <span className="text-xs text-muted-foreground">{report.mappings.length} ítems</span>
          </div>
          <div className="flex-1 overflow-y-auto p-2 bg-white">
            <JobHierarchy
              mappings={report.mappings}
              selectedItemId={selectedItemUid || undefined}
              statuses={statuses}
              currentMappings={mappings}
              onSelectItem={(item: any) => setSelectedItemUid(item._uid)}
            />
          </div>
        </Card>

        {/* Right: Item Detail Panel - Remove overflow hidden to let it stretch naturally */}
        <Card className="flex-1 flex flex-col p-6 bg-white border-2 border-slate-100 shadow-sm relative">
          {renderDetailPanel()}
        </Card>
      </div>
    </div>
  );
}
