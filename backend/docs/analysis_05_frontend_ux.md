# Análisis Completo del Sistema BoQ - Mejoras para Producción

## Documento 5: Frontend UI/UX y Proceso de Revisión Humana

### Estado Actual

El frontend proporciona interfaces para:
1. **Upload** (`/process`): Carga de archivos V2 y V3
2. **Progress Tracking**: Monitoreo de procesamiento
3. **Review** (`/review/v2`, `/review/v3`): Revisión de mapeos
4. **Dashboard**: Overview y KPIs

---

## 5.1 Carga de Archivos y Progress Tracking

### ✅ Fortalezas

- **Drag & Drop**: UX fluida
- **Progress Bar**: Feedback visual
- **Audio Notifications**: Alertas de completado

### ❌ Problemas Identificados

#### P1.1: Validación de Archivos Solo en Backend

```tsx
// frontend/process/page.tsx
// NO hay validación de tipo/tamaño en frontend
const handleUpload = async () => {
    const formData = new FormData();
    formData.append('file_v2', fileV2);
    ...
}
```

**Problema**:
- Usuario sube archivo de 500MB → viaja todo al servidor → error
- Desperdicio de tiempo y ancho de banda

**Impacto**: 🟡 **ALTO**  
- UX pobre
- Carga en servidor innecesaria

#### P1.2: Progress Tracking Genérico

El frontend poll ea `/status/{job_id}` cada 2 segundos, pero solo muestra:
- Stage name
- Progress %

**Falta**:
- Items procesados / Total
- Tiempo estimado restante
- Warnings/errores durante procesamiento

#### P1.3: Sin Cancelación de Jobs

Una vez iniciado el procesamiento, no hay forma de cancelarlo.

**Problema**: Usuario sube archivo incorrecto → debe esperar 10 minutos hasta que termine.

### 🎯 Mejoras Propuestas

#### M1.1: Validación Frontend Robusta

**Nivel de Prioridad**: 🟡 **ALTO**

```tsx
// Validación antes de upload
function validateFile(file: File): {valid: boolean, error?: string} {
    // 1. Validar extensión
    const validExtensions = ['.pdf', '.xlsx', '.xls'];
    const ext = file.name.toLowerCase().slice(file.name.lastIndexOf('.'));
    
    if (!validExtensions.includes(ext)) {
        return {valid: false, error: `Formato inválido. Usa: ${validExtensions.join(', ')}`};
    }
    
    // 2. Validar tamaño (max 50MB)
    const maxSize = 50 * 1024 * 1024;  // 50MB
    if (file.size > maxSize) {
        return {valid: false, error: `Archivo muy grande (${(file.size/1024/1024).toFixed(1)}MB). Máximo: 50MB`};
    }
    
    // 3. Validar que no esté vacío
    if (file.size === 0) {
        return {valid: false, error: \"Archivo vacío\"};
    }
    
    return {valid: true};
}

// Uso
const handleFileSelect = (file: File, type: 'v2' | 'v3') => {
    const validation = validateFile(file);
    
    if (!validation.valid) {
        toast({
            variant: \"destructive\",
            title: \"Archivo inválido\",
            description: validation.error
        });
        return;
    }
    
    // Proceder...
    if (type === 'v2') setFileV2(file);
    else setFileV3(file);
};
```

**Beneficios**:
- ✅ Feedback inmediato
- ✅ Menos carga en servidor
- ✅ Mejor UX

**Esfuerzo**: 2 horas  
**ROI**: Alto

---

#### M1.2: Progress Tracking Detallado

**Nivel de Prioridad**: 🟡 **ALTO**

**Backend**: Expandir `/status/{job_id}` response:

```python
# boq/api/main.py
@app.get(\"/status/{job_id}\")
def get_status(job_id: str):
    return {
        \"id\": job_id,
        \"status\": \"processing\",
        \"stage\": \"vector_matching\",
        \"progress\": 65,
        
        # NUEVO: Detalles granulares
        \"details\": {
            \"items_processed\": 650,
            \"total_items\": 1000,
            \"current_item_id\": \"CIVIL.023\",
            \"estimated_time_remaining_seconds\": 120,
            \"start_time\": \"2024-01-15T10:30:00Z\"
        },
        
        # NUEVO: Warnings
        \"warnings\": [
            \"Low OCR quality detected on page 5\",
            \"3 items without clear V3 match (ambiguous)\"
        ],
        
        # NUEVO: Métricas
        \"metrics\": {
            \"avg_similarity_score\": 0.78,
            \"historical_matches_used\": 45,
            \"items_requiring_review\": 12
        }
    }
```

**Frontend**:

```tsx
function ProgressPanel({ jobStatus }: {jobStatus: JobStatus}) {
    const { details, warnings, metrics } = jobStatus;
    
    return (
        <Card>
            <CardHeader>
                <CardTitle>Procesamiento en Curso</CardTitle>
            </CardHeader>
            <CardContent className=\"space-y-4\">
                {/* Progress Bar */}
                <Progress value={jobStatus.progress} />
                
                {/* Items Counter */}
                <div className=\"text-sm text-muted-foreground\">
                    {details.items_processed} / {details.total_items} ítems procesados
                </div>
                
                {/* ETA */}
                <div className=\"text-sm\">
                    Tiempo estimado: {formatDuration(details.estimated_time_remaining_seconds)}
                </div>
                
                {/* Current Stage */}
                <Badge>{jobStatus.stage}</Badge>
                
                {/* Warnings */}
                {warnings && warnings.length > 0 && (
                    <Alert variant=\"warning\">
                        <AlertTitle>Advertencias</AlertTitle>
                        <ul>
                            {warnings.map((w, i) => <li key={i}>{w}</li>)}
                        </ul>
                    </Alert>
                )}
                
                {/* Metrics Preview */}
                <div className=\"grid grid-cols-3 gap-2 text-xs\">
                    <div>
                        <div className=\"font-semibold\">Similitud Promedio</div>
                        <div>{(metrics.avg_similarity_score * 100).toFixed(0)}%</div>
                    </div>
                    <div>
                        <div className=\"font-semibold\">Matches Históricos</div>
                        <div>{metrics.historical_matches_used}</div>
                    </div>
                    <div>
                        <div className=\"font-semibold\">Requieren Revisión</div>
                        <div>{metrics.items_requiring_review}</div>
                    </div>
                </div>
            </CardContent>
        </Card>
    );
}
```

**Beneficios**:
- ✅ Usuario informado en todo momento
- ✅ Detecta problemas temprano
- ✅ Expectativas realistas de tiempo

**Esfuerzo**: 6 horas  
**ROI**: Alto

---

#### M1.3: Cancelación de Jobs

**Nivel de Prioridad**: 🟢 **MEDIO**

**Backend**:

```python
# Global job storage
active_jobs: Dict[str, dict] = {}

@app.post(\"/cancel/{job_id}\")
def cancel_job(job_id: str):
    if job_id in active_jobs:
        active_jobs[job_id][\"status\"] = \"cancelled\"
        active_jobs[job_id][\"cancel_requested\"] = True
        return {\"message\": \"Job cancellation requested\"}
    raise HTTPException(404, \"Job not found\")

# En pipeline, check periódicamente
def process_items(job_id):
    for item in items:
        # Check si se solicitó cancelación
        if active_jobs[job_id].get(\"cancel_requested\"):
            print(f\"Job {job_id} cancelled by user\")
            active_jobs[job_id][\"status\"] = \"cancelled\"
            return
        
        # Procesar ítem...
```

**Frontend**:

```tsx
<Button 
    variant=\"destructive\" 
    onClick={() => cancelJob(jobId)}
>
    <X className=\"h-4 w-4 mr-2\" />
    Cancelar Procesamiento
</Button>
```

**Esfuerzo**: 4 horas  
**ROI**: Medio

---

## 5.2 Interfaz de Revisión

### ✅ Fortalezas

- **MappingCard**: Visualiza V2 item y top-3 sugerencias
- **Radio Selection**: Fácil selección
- **Comments**: Campo para observaciones

### ❌ Problemas Identificados

####  P2.1: Solo Muestra Top 3 de 5 Sugerencias

```tsx
// MappingCard.tsx línea 62
{mapping.top_5_suggestions.slice(0, 3).map(...)}
```

**Problema**: Usuario no ve las sugerencias 4 y 5, que podrían ser válidas.

#### P2.2: Sin Comparación Visual V2 vs V3

La UI muestra V2 arriba y sugerencias V3 abajo, pero:
- No hay comparación lado a lado
- No se resaltan diferencias/similitudes
- No muestra unidades, cantidades, precios lado a lado

#### P2.3: Sin Contexto de Vecinos

Aunque el backend incluye prev/next items, el frontend NO los muestra.

**Pérdida**: Usuario no puede validar si el match tiene sentido en el contexto secuencial.

#### P2.4: Sin Búsqueda Manual

Si ninguna de las 5 sugerencias es correcta, el usuario solo puede "rechazar". No hay forma de buscar manualmente en todo el V3 catalog.

#### P2.5: Review Lineal (No Priorizado)

El usuario revisa ítems en orden secuencial. Debería priorizar:
- Ítems con baja confianza (ambiguos)
- Ítems sin precedentes históricos
- Ítems de alto valor económico

### 🎯 Mejoras Propuestas

#### M2.1: Mostrar Todas las Sugerencias (Expansible)

**Nivel de Prioridad**: 🟡 **ALTO**

```tsx
interface MappingCardProps {
    mapping: MappingItem;
    showAllSuggestions?: boolean;
}

function MappingCard({ mapping, showAllSuggestions = false }: MappingCardProps) {
    const [expanded, setExpanded] = useState(showAllSuggestions);
    
    const suggestionsToShow = expanded 
        ? mapping.top_5_suggestions 
        : mapping.top_5_suggestions.slice(0, 3);
    
    return (
        <Card>
            {/* ... */}
            
            {suggestionsToShow.map((sug, idx) => (
                <SuggestionCard key={sug.id} suggestion={sug} index={idx} />
            ))}
            
            {!expanded && mapping.top_5_suggestions.length > 3 && (
                <Button 
                    variant=\"ghost\" 
                    size=\"sm\"
                    onClick={() => setExpanded(true)}
                >
                    Ver {mapping.top_5_suggestions.length - 3} sugerencias más
                </Button>
            )}
        </Card>
    );
}
```

**Esfuerzo**: 1 hora  
**ROI**: Medio-Alto

---

#### M2.2: Comparación Side-by-Side

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```tsx
function ComparisonView({ v2Item, v3Suggestion }: Props) {
    return (
        <div className=\"grid grid-cols-2 gap-4\">
            {/* V2 Column */}
            <Card>
                <CardHeader className=\"bg-slate-50\">
                    <CardTitle className=\"text-sm\">V2 (Legacy)</CardTitle>
                </CardHeader>
                <CardContent className=\"space-y-2\">
                    <div>
                        <Label>ID</Label>
                        <div className=\"font-mono\">{v2Item.v2_item_id}</div>
                    </div>
                    <div>
                        <Label>Descripción</Label>
                        <div>{v2Item.v2_description}</div>
                    </div>
                    <div className=\"grid grid-cols-3 gap-2\">
                        <div>
                            <Label>Unidad</Label>
                            <div>{v2Item.v2_full_item.unit}</div>
                        </div>
                        <div>
                            <Label>Cantidad</Label>
                            <div>{v2Item.v2_full_item.quantity}</div>
                        </div>
                        <div>
                            <Label>P.U.</Label>
                            <div>{v2Item.v2_full_item.unit_price}</div>
                        </div>
                    </div>
                    {v2Item.v2_full_item.notes && (
                        <div>
                            <Label>Notas</Label>
                            <div className=\"text-sm text-muted-foreground\">
                                {v2Item.v2_full_item.notes}
                            </div>
                        </div>
                    )}
                </CardContent>
            </Card>
            
            {/* V3 Column */}
            <Card className=\"border-primary\">
                <CardHeader className=\"bg-primary/5\">
                    <CardTitle className=\"text-sm flex items-center justify-between\">
                        V3 (Match Propuesto)
                        <Badge>{(v3Suggestion.score * 100).toFixed(0)}%</Badge>
                    </CardTitle>
                </CardHeader>
                <CardContent className=\"space-y-2\">
                    <div>
                        <Label>ID</Label>
                        <div className=\"font-mono\">{v3Suggestion.v3_item_id}</div>
                    </div>
                    <div>
                        <Label>Descripción</Label>
                        <div>{v3Suggestion.v3_description}</div>
                        
                        {/* Highlight differences */}
                        <DiffHighlight 
                            v2Text={v2Item.v2_description}
                            v3Text={v3Suggestion.v3_description}
                        />
                    </div>
                    <div className=\"grid grid-cols-3 gap-2\">
                        <div>
                            <Label>Unidad</Label>
                            <div className={
                                v2Item.v2_full_item.unit !== v3Suggestion.v3_full_item?.unit 
                                ? \"text-orange-600 font-semibold\" 
                                : \"\"
                            }>
                                {v3Suggestion.v3_full_item?.unit}
                            </div>
                        </div>
                        {/* Similar para qty y price */}
                    </div>
                    <div>
                        <Label>Razonamiento IA</Label>
                        <div className=\"text-sm bg-blue-50 p-2 rounded\">
                            {v3Suggestion.reasoning}
                        </div>
                    </div>
                </CardContent>
            </Card>
        </div>
    );
}
```

**Beneficios**:
- ✅ Validación visual inmediata
- ✅ Detecta discrepancias (ej: unidad diferente)
- ✅ UX profesional

**Esfuerzo**: 8 horas  
**ROI**: 🔥 **Muy Alto**

---

#### M2.3: Mostrar Contexto de Vecinos

**Nivel de Prioridad**: 🟡 **ALTO**

```tsx
function NeighborContext({ prevItem, nextItem }: {
    prevItem?: NeighborContext,
    nextItem?: NeighborContext
}) {
    if (!prevItem && !nextItem) return null;
    
    return (
        <Card className=\"bg-slate-50\">
            <CardHeader>
                <CardTitle className=\"text-sm\">Contexto Secuencial</CardTitle>
            </CardHeader>
            <CardContent className=\"space-y-2 text-xs\">
                {prevItem && (
                    <div className=\"flex items-center gap-2\">
                        <ChevronUp className=\"h-3 w-3\" />
                        <span className=\"font-mono\">{prevItem.id}</span>
                        <span className=\"text-muted-foreground\">{prevItem.description.slice(0, 50)}...</span>
                    </div>
                )}
                
                <div className=\"flex items-center gap-2 font-semibold\">
                    <div className=\"w-6 h-0.5 bg-primary\" />
                    <span>Ítem Actual</span>
                </div>
                
                {nextItem && (
                    <div className=\"flex items-center gap-2\">
                        <ChevronDown className=\"h-3 w-3\" />
                        <span className=\"font-mono\">{nextItem.id}</span>
                        <span className=\"text-muted-foreground\">{nextItem.description.slice(0, 50)}...</span>
                    </div>
                )}
            </CardContent>
        </Card>
    );
}
```

**Esfuerzo**: 4 horas  
**ROI**: Alto

---

#### M2.4: Búsqueda Manual en todo V3

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```tsx
function ManualSearchDialog({ v3Catalog, onSelect }: Props) {
    const [searchTerm, setSearchTerm] = useState(\"\");
    const [filteredItems, setFilteredItems] = useState([]);
    
    const handleSearch = (term: string) => {
        setSearchTerm(term);
        
        // Búsqueda fuzzy en todo el catálogo V3
        const results = v3Catalog.filter(item =>
            item.description.toLowerCase().includes(term.toLowerCase()) ||
            item.id.toLowerCase().includes(term.toLowerCase())
        ).slice(0, 20);  // Top 20 resultados
        
        setFilteredItems(results);
    };
    
    return (
        <Dialog>
            <DialogTrigger asChild>
                <Button variant=\"outline\" size=\"sm\">
                    <Search className=\"h-4 w-4 mr-2\" />
                    Buscar Manualmente
                </Button>
            </DialogTrigger>
            <DialogContent className=\"max-w-3xl\">
                <DialogHeader>
                    <DialogTitle>Buscar en Catálogo V3</DialogTitle>
                </DialogHeader>
                
                <Input 
                    placeholder=\"Buscar por ID o descripción...\"
                    value={searchTerm}
                    onChange={(e) => handleSearch(e.target.value)}
                    autoFocus
                />
                
                <div className=\"max-h-96 overflow-y-auto\">
                    {filteredItems.map(item => (
                        <div 
                            key={item.id}
                            className=\"p-2 hover:bg-accent cursor-pointer rounded\"
                            onClick={() => onSelect(item)}
                        >
                            <div className=\"font-mono text-sm\">{item.id}</div>
                            <div className=\"text-sm\">{item.description}</div>
                        </div>
                    ))}
                </div>
            </DialogContent>
        </Dialog>
    );
}
```

**Beneficios**:
- ✅ Usuario no bloqueado si sugerencias fallan
- ✅ Flexibilidad total
- ✅ Esencial para casos edge

**Esfuerzo**: 6 horas  
**ROI**: 🔥 **Muy Alto**

---

#### M2.5: Priorización Inteligente de Reviews

**Nivel de Prioridad**: 🔴 **CRÍTICO**

```tsx
// Backend: Calcular priority score
function calculate_review_priority(mapping: ItemMapping) -> float:
    priority = 0.0
    
    # 1. Baja confianza = alta prioridad
    if mapping.top_5_suggestions:
        top_score = mapping.top_5_suggestions[0].score
        if top_score < 0.8:
            priority += (1.0 - top_score) * 2.0  # Weight: 2x
    
    # 2. Sin precedentes históricos = prioridad media
    if not mapping.historical_match_used:
        priority += 0.5
    
    # 3. Alto valor económico = alta prioridad
    if mapping.v2_full_item:
        total_value = mapping.v2_full_item.quantity * mapping.v2_full_item.unit_price
        if total_value > 10000:  # Threshold
            priority += 1.0
    
    # 4. Scores muy cercanos (ambigüedad)
    if len(mapping.top_5_suggestions) >= 2:
        diff = mapping.top_5_suggestions[0].score - mapping.top_5_suggestions[1].score
        if diff < 0.05:
            priority += 0.8
    
    return priority

# Frontend: Ordenar por prioridad
const sortedMappings = [...mappings].sort((a, b) => 
    b.review_priority - a.review_priority
);

// UI: Indicador visual
<Badge variant={
    mapping.review_priority > 2.0 ? \"destructive\" :
    mapping.review_priority > 1.0 ? \"warning\" :
    \"secondary\"
}>
    Prioridad: {mapping.review_priority > 2.0 ? \"Alta\" : 
                mapping.review_priority > 1.0 ? \"Media\" : \"Baja\"}
</Badge>
```

**Beneficios**:
- ✅ Usuario revisa primero lo crítico
- ✅ Ahorra tiempo
- ✅ Reduce errores costosos

**Esfuerzo**: 5 horas  
**ROI**: 🔥 **Enorme**

---

## Resumen de Mejoras - Documento 5

| ID | Mejora | Prioridad | Esfuerzo | ROI | Impact |
|----|--------|-----------|----------|-----|--------|
| M1.1 | Validación Frontend | 🟡 Alto | 2h | Alto | Mejor UX |
| M1.2 | Progress Tracking Detallado | 🟡 Alto | 6h | Alto | Usuario informado |
| M1.3 | Cancelación de Jobs | 🟢 Medio | 4h | Medio | Flexibilidad |
| M2.1 | Mostrar Top-5 Completo | 🟡 Alto | 1h | Medio-Alto | Más opciones |
| M2.2 | Comparación Side-by-Side | 🔴 Crítico | 8h | Muy Alto | Validación visual |
| M2.3 | Contexto de Vecinos | 🟡 Alto | 4h | Alto | Mejor validación |
| M2.4 | Búsqueda Manual | 🔴 Crítico | 6h | Muy Alto | Flexibilidad total |
| M2.5 | Priorización Inteligente | 🔴 Crítico | 5h | Enorme | Eficiencia máxima |

**Total Esfuerzo**: ~36 horas  
**Impacto Estimado**: +50% velocidad de revisión, -70% errores

---

*Continúa en Documento 6: Performance, Escalabilidad y Resumen Ejecutivo*
