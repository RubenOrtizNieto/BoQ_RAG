'use client';

import { useState, useEffect } from 'react';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle, CardDescription } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Progress } from '@/components/ui/progress';
import { Trash2, Upload, FileSpreadsheet, CheckCircle2, AlertTriangle, XCircle } from 'lucide-react';
import api, { API_BASE_URL } from '@/lib/api';
import { deleteJob } from '@/lib/api';
import { useDataMode } from '@/contexts/data-mode-context';
import { ModeBadge } from '@/components/mode-badge';
import { createMockProgressSimulator } from '@/lib/mock-data';

export default function ProcessPage() {
    const { isDemo } = useDataMode();
    const [fileV2, setFileV2] = useState<File | null>(null);
    const [fileV3, setFileV3] = useState<File | null>(null);
    const [technology, setTechnology] = useState('PV');
    const [jobId, setJobId] = useState<string | null>(null);
    const [status, setStatus] = useState<any>(null);
    const [loading, setLoading] = useState(false);
    const [error, setError] = useState<string | null>(null);

    // --- Audio Notification ---
    const playSound = () => {
        const audio = new Audio('/sounds/complete.mp3'); // Ensure this file exists in public/sounds
        audio.play().catch(e => console.error("Audio play failed", e));
    };

    const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>, version: 'v2' | 'v3') => {
        if (e.target.files && e.target.files[0]) {
            if (version === 'v2') setFileV2(e.target.files[0]);
            else setFileV3(e.target.files[0]);
        }
    };

    const startProcess = async () => {
        if (!fileV2 && !isDemo) {
            setError("Please upload the V2 Excel file.");
            return;
        }

        setLoading(true);
        setError(null);
        setStatus(null);

        if (isDemo) {
            // Demo mode: simulate background job
            const mockJobId = 'mock-job-' + Date.now();
            setJobId(mockJobId);

            // Start mock progress simulation
            const cleanup = createMockProgressSimulator((updatedJob) => {
                setStatus(updatedJob);
                if (updatedJob.progress === 100) {
                    setLoading(false);
                    playSound();
                }
            });

            return;
        }

        // Real mode: actual API call
        const formData = new FormData();
        formData.append('file_v2', fileV2!);
        if (fileV3) formData.append('file_v3', fileV3);
        formData.append('technology', technology);

        try {
            const response = await api.post('/upload', formData, {
                headers: {
                    'Content-Type': 'multipart/form-data'
                }
            });
            setJobId(response.data.id);
        } catch (err: any) {
            console.error(err);
            setError(err.response?.data?.detail || "Failed to start process.");
            setLoading(false);
        }
    };

    const cancelProcess = async () => {
        if (!jobId) return;

        try {
            if (!isDemo) {
                await deleteJob(jobId);
            }
            // Reset everything
            reset();
        } catch (err: any) {
            console.error(err);
            setError("Failed to cancel process.");
        }
    };

    // --- Polling (only in real mode) ---
    useEffect(() => {
        // Skip polling in demo mode
        if (isDemo) return;

        let interval: NodeJS.Timeout;

        if (jobId && (!status || status.status !== 'completed' && status.status !== 'failed')) {
            interval = setInterval(async () => {
                try {
                    const res = await api.get(`/status/${jobId}`);
                    setStatus(res.data);

                    if (res.data.status === 'completed') {
                        setLoading(false);
                        playSound();
                        clearInterval(interval);
                    } else if (res.data.status === 'failed') {
                        setLoading(false);
                        setError(res.data.message);
                        clearInterval(interval);
                    }
                } catch (err) {
                    console.error("Polling error", err);
                }
            }, 2000);
        }
        return () => clearInterval(interval);
    }, [jobId, status, isDemo]);


    const reset = () => {
        setFileV2(null);
        setFileV3(null);
        setJobId(null);
        setStatus(null);
        setError(null);
        setLoading(false);
    }


    return (
        <div className="flex flex-col gap-8 p-8 max-w-4xl mx-auto">
            <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                    <h1 className="text-3xl font-bold tracking-tight">Nuevo Proceso de Mapeo</h1>
                    <ModeBadge />
                </div>
                <Button variant="outline" onClick={reset} disabled={loading}>Reset</Button>
            </div>

            <div className="grid gap-8 md:grid-cols-2">
                {/* --- Upload Form --- */}
                <Card>
                    <CardHeader>
                        <CardTitle>Configuración</CardTitle>
                        <CardDescription>Sube los archivos y define la tecnología.</CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-4">

                        <div className="space-y-2">
                            <Label>Tecnología</Label>
                            <Select value={technology} onValueChange={setTechnology} disabled={loading || !!jobId}>
                                <SelectTrigger>
                                    <SelectValue placeholder="Select Tech" />
                                </SelectTrigger>
                                <SelectContent>
                                    <SelectItem value="WF">WF (Wind Farm)</SelectItem>
                                    <SelectItem value="PV">PV (Photovoltaic)</SelectItem>
                                    <SelectItem value="SET">SET (Substation)</SelectItem>
                                    <SelectItem value="HVL">HVL (High Voltage Line)</SelectItem>
                                </SelectContent>
                            </Select>
                        </div>

                        <div className="space-y-2">
                            <Label>Archivo V2 (Legacy) - Excel/PDF</Label>
                            <Input type="file" accept=".xlsx,.xls,.pdf" onChange={(e) => handleFileChange(e, 'v2')} disabled={loading || !!jobId} />
                        </div>

                        <div className="space-y-2">
                            <Label>Archivo V3 (Template) - Opcional</Label>
                            <Input type="file" accept=".xlsx,.xls,.pdf" onChange={(e) => handleFileChange(e, 'v3')} disabled={loading || !!jobId} />
                            <p className="text-xs text-muted-foreground">Si no se adjunta, se usará el template estándar de la tecnología.</p>
                        </div>

                        <Button className="w-full" onClick={startProcess} disabled={loading || !!jobId || !fileV2}>
                            {loading ? "Iniciando..." : "Comenzar Mapeo"}
                        </Button>

                        {error && (
                            <div className="flex items-center gap-2 p-3 text-sm text-red-500 bg-red-50 rounded-md border border-red-200">
                                <AlertTriangle className="h-4 w-4" />
                                <span>{error}</span>
                            </div>
                        )}

                    </CardContent>
                </Card>

                {/* --- Status & Progress --- */}
                <Card className="h-full">
                    <CardHeader>
                        <CardTitle>Estado del Proceso</CardTitle>
                        <CardDescription>Monitoreo en tiempo real.</CardDescription>
                    </CardHeader>
                    <CardContent className="flex flex-col justify-center h-64 gap-6">
                        {!jobId ? (
                            <div className="flex flex-col items-center text-muted-foreground gap-2">
                                <Upload className="h-12 w-12 opacity-20" />
                                <p>Esperando inicio...</p>
                            </div>
                        ) : (
                            <div className="space-y-6">
                                <div className="space-y-2">
                                    <div className="flex justify-between text-sm font-medium">
                                        <span>Etapa: {status?.stage || 'Iniciando...'}</span>
                                        <span>{Math.round(status?.progress || 0)}%</span>
                                    </div>
                                    <Progress value={status?.progress || 0} className="h-3" />
                                    <p className="text-xs text-muted-foreground h-4">{status?.message}</p>
                                </div>

                                {status?.status !== 'completed' && status?.status !== 'failed' && (
                                    <div className="flex justify-center pt-2">
                                        <Button variant="outline" size="sm" onClick={cancelProcess} className="text-destructive hover:text-destructive-foreground hover:bg-destructive">
                                            <XCircle className="h-4 w-4 mr-2" /> Cancelar Proceso
                                        </Button>
                                    </div>
                                )}

                                {status?.status === 'completed' && (
                                    <div className="flex flex-col items-center gap-4 mt-4 animate-in fade-in zoom-in duration-500">
                                        <div className="flex items-center gap-2 text-green-600 font-bold text-lg">
                                            <CheckCircle2 className="h-8 w-8" />
                                            <span>¡Proceso Completado!</span>
                                        </div>
                                        <div className="flex gap-4 w-full">
                                            <Button className="flex-1" variant="outline" asChild>
                                                <a href={`/review/v3/${jobId}`}>Ir a Revisión</a>
                                            </Button>
                                            <Button className="flex-1" variant="default" asChild>
                                                {/* Direct download link */}
                                                <a href={`${API_BASE_URL}/result/${jobId}`} target="_blank">Descargar Excel</a>
                                            </Button>
                                        </div>
                                    </div>
                                )}
                            </div>
                        )}
                    </CardContent>
                </Card>
            </div>
        </div>
    );
}
