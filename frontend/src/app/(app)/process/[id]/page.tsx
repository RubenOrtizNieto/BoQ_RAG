'use client';

import { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { Job, ItemMapping, BoQStructure } from '@/types/job';
import { getJobReportConfig, getJobStatus, confirmBoqMappings } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { JobHierarchy } from '@/components/boq/JobHierarchy';
import { ItemDetailPanel } from '@/components/boq/ItemDetailPanel';
import { Loader2, ArrowLeft, Download, Save, CheckCircle2 } from 'lucide-react';
import { Card } from '@/components/ui/card';
import { useToast } from '@/hooks/use-toast';
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export default function ProcessPage() {
    const { toast } = useToast();
    const params = useParams();
    const router = useRouter();
    const jobId = params.id as string;

    const [job, setJob] = useState<Job | null>(null);
    const [boqData, setBoqData] = useState<BoQStructure | null>(null);
    const [loading, setLoading] = useState(true);
    const [selectedItem, setSelectedItem] = useState<ItemMapping | null>(null);
    const [unsavedChanges, setUnsavedChanges] = useState<Record<string, string>>({});

    useEffect(() => {
        const loadData = async () => {
            try {
                const [jobData, reportData] = await Promise.all([
                    getJobStatus(jobId),
                    getJobReportConfig(jobId)
                ]);
                setJob(jobData);
                setBoqData(reportData);

                // Select first item by default if available
                if (reportData.mappings && reportData.mappings.length > 0) {
                    setSelectedItem(reportData.mappings[0]);
                }
            } catch (error) {
                console.error("Error loading process data:", error);
                toast({
                    variant: "destructive",
                    title: "Error cargando datos",
                    description: "No se pudo recuperar la información del proceso."
                });
            } finally {
                setLoading(false);
            }
        };

        if (jobId) {
            loadData();
        }
    }, [jobId]);

    const handleSelectItem = (item: ItemMapping) => {
        setSelectedItem(item);
    };

    const handleConfirmMatch = (v2Id: string, v3Id: string) => {
        setUnsavedChanges(prev => ({
            ...prev,
            [v2Id]: v3Id
        }));

        // Optimistic update locally
        if (boqData) {
            const updatedMappings = boqData.mappings.map(m =>
                m.v2_item_id === v2Id ? { ...m, best_match_v3_id: v3Id, review_priority: 0 } : m
            );
            setBoqData({ ...boqData, mappings: updatedMappings });

            // Update selected item reference
            const updatedItem = updatedMappings.find(m => m.v2_item_id === v2Id);
            if (updatedItem) setSelectedItem(updatedItem);
        }

        toast({
            title: "Selección guardada temporalmente",
            description: "No olvides guardar los cambios al finalizar."
        });
    };

    const handleSaveAll = async () => {
        if (Object.keys(unsavedChanges).length === 0) return;

        try {
            await confirmBoqMappings(unsavedChanges);
            setUnsavedChanges({});
            toast({
                title: "Cambios guardados",
                description: "Las confirmaciones se han registrado correctamente.",
                variant: "default"
            });
        } catch (error) {
            toast({
                variant: "destructive",
                title: "Error al guardar",
                description: "Hubo un problema al guardar los cambios."
            });
        }
    };

    const handleDownloadExcel = (withTraceability: boolean = true) => {
        // Direct link to download endpoint
        window.open(`${process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000'}/result/${jobId}?traceability=${withTraceability}`, '_blank');
    };

    if (loading) {
        return (
            <div className="flex h-screen items-center justify-center">
                <Loader2 className="h-8 w-8 animate-spin text-primary" />
                <span className="ml-2">Cargando detalles del proceso...</span>
            </div>
        );
    }

    if (!job || !boqData) {
        return (
            <div className="p-8 text-center">
                <h2 className="text-xl font-bold text-red-600">Proceso no encontrado</h2>
                <Button onClick={() => router.push('/dashboard')} className="mt-4">
                    <ArrowLeft className="mr-2 h-4 w-4" /> Volver al Dashboard
                </Button>
            </div>
        );
    }

    return (
        <div className="flex flex-col h-[calc(100vh-4rem)] gap-4 p-4">
            {/* Header Toolbar */}
            <header className="flex items-center justify-between border-b pb-4">
                <div className="flex items-center gap-4">
                    <Button variant="ghost" size="icon" onClick={() => router.push('/dashboard')}>
                        <ArrowLeft className="h-5 w-5" />
                    </Button>
                    <div>
                        <h1 className="text-xl font-bold flex items-center gap-2">
                            {boqData.project_title || "Proyecto sin Título"}
                            <span className="text-sm font-normal text-muted-foreground px-2 py-0.5 bg-slate-100 rounded">
                                {job.technology}
                            </span>
                        </h1>
                        <p className="text-xs text-muted-foreground">ID: {job.id}</p>
                    </div>
                </div>
                <div className="flex items-center gap-2">
                    {Object.keys(unsavedChanges).length > 0 && (
                        <Button onClick={handleSaveAll} variant="default" className="animate-pulse">
                            <Save className="mr-2 h-4 w-4" /> Guardar ({Object.keys(unsavedChanges).length})
                        </Button>
                    )}
                    <DropdownMenu>
                        <DropdownMenuTrigger asChild>
                            <Button variant="outline">
                                <Download className="mr-2 h-4 w-4" /> Descargar Excel
                            </Button>
                        </DropdownMenuTrigger>
                        <DropdownMenuContent align="end">
                            <DropdownMenuItem onClick={() => handleDownloadExcel(true)}>
                                Con Trazabilidad (IA)
                            </DropdownMenuItem>
                            <DropdownMenuItem onClick={() => handleDownloadExcel(false)}>
                                Exportación Limpia
                            </DropdownMenuItem>
                        </DropdownMenuContent>
                    </DropdownMenu>
                </div>
            </header>

            {/* Main Content Area */}
            <div className="flex flex-1 gap-4 overflow-hidden">
                {/* Left: Hierarchy Tree */}
                <Card className="w-1/3 flex flex-col min-w-[300px]">
                    <div className="p-3 border-b bg-slate-50 font-medium text-sm flex justify-between items-center">
                        <span>Estructura del Presupuesto</span>
                        <span className="text-xs text-muted-foreground">{boqData.mappings.length} ítems</span>
                    </div>
                    <div className="flex-1 overflow-y-auto p-2">
                        <JobHierarchy
                            mappings={boqData.mappings}
                            selectedItemId={selectedItem?.v2_item_id}
                            onSelectItem={handleSelectItem}
                        />
                    </div>
                </Card>

                {/* Right: Detail Panel */}
                <Card className="flex-1 flex flex-col overflow-hidden p-6 bg-white shadow-sm border-2 border-slate-100">
                    {selectedItem ? (
                        <ItemDetailPanel
                            mapping={selectedItem}
                            onConfirmMatch={handleConfirmMatch}
                        />
                    ) : (
                        <div className="flex h-full items-center justify-center text-muted-foreground">
                            Selecciona un ítem de la izquierda para ver detalles
                        </div>
                    )}
                </Card>
            </div>
        </div>
    );
}
