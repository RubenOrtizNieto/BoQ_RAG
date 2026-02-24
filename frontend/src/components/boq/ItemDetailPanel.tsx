'use client';

import { useState } from 'react';
import { ItemMapping, MatchSuggestion } from '@/types/job';
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Label } from '@/components/ui/label';
import { Separator } from '@/components/ui/separator';
import { Check, ArrowRight, CornerDownRight, Info } from 'lucide-react';
import { cn } from '@/lib/utils';
import {
    Tooltip,
    TooltipContent,
    TooltipProvider,
    TooltipTrigger,
} from "@/components/ui/tooltip";

interface ItemDetailPanelProps {
    mapping: ItemMapping;
    onConfirmMatch: (mappingId: string, v3Id: string) => void;
}

export function ItemDetailPanel({ mapping, onConfirmMatch }: ItemDetailPanelProps) {
    const [selectedV3Id, setSelectedV3Id] = useState<string>(
        mapping.best_match_v3_id || mapping.top_5_suggestions?.[0]?.v3_item_id || ""
    );

    const handleConfirm = () => {
        onConfirmMatch(mapping.v2_item_id, selectedV3Id);
    };

    return (
        <div className="flex flex-col h-full gap-4">
            {/* Contexto Superior: V2 Item */}
            <Card className="border-l-4 border-l-blue-500">
                <CardHeader className="py-3 bg-slate-50">
                    <CardTitle className="text-sm font-mono text-muted-foreground">
                        {mapping.v2_item_id}
                    </CardTitle>
                    <div className="text-lg font-semibold">{mapping.v2_description}</div>
                </CardHeader>
                <CardContent className="pt-4 grid grid-cols-3 gap-4 text-sm">
                    <div>
                        <span className="text-muted-foreground block text-xs">Unidad</span>
                        <span className="font-medium">{mapping.v2_full_item?.unit || "-"}</span>
                    </div>
                    <div>
                        <span className="text-muted-foreground block text-xs">Cantidad</span>
                        <span className="font-medium">{mapping.v2_full_item?.quantity || "-"}</span>
                    </div>
                    <div>
                        <span className="text-muted-foreground block text-xs">Precio Unit.</span>
                        <span className="font-medium">{mapping.v2_full_item?.unit_price || "-"}</span>
                    </div>
                    {mapping.v2_full_item?.notes && (
                        <div className="col-span-3 mt-2 bg-yellow-50 p-2 rounded text-xs">
                            <span className="font-bold">Nota:</span> {mapping.v2_full_item.notes}
                        </div>
                    )}
                </CardContent>
            </Card>

            <Separator className="my-2" />

            <div className="flex items-center justify-between">
                <h3 className="font-semibold text-lg">Candidatos V3 (Maestro)</h3>
                <Badge variant="outline">
                    {mapping.historical_match_used ? "Match Histórico" : "Sugerencia IA"}
                </Badge>
            </div>

            {/* Lista de Sugerencias */}
            <div className="flex-1 overflow-y-auto pr-2 space-y-3">
                <RadioGroup value={selectedV3Id} onValueChange={setSelectedV3Id}>
                    {mapping.top_5_suggestions.map((sug) => (
                        <SuggestionCard
                            key={sug.v3_item_id}
                            suggestion={sug}
                            isSelected={selectedV3Id === sug.v3_item_id}
                        />
                    ))}
                </RadioGroup>
            </div>

            {/* Acciones */}
            <div className="pt-4 border-t sticky bottom-0 bg-background">
                <Button className="w-full" size="lg" onClick={handleConfirm} disabled={!selectedV3Id}>
                    <Check className="mr-2 h-5 w-5" /> Confirmar Selección
                </Button>
            </div>
        </div>
    );
}

function SuggestionCard({ suggestion, isSelected }: { suggestion: MatchSuggestion, isSelected: boolean }) {
    const confidence = (suggestion.score * 100).toFixed(0);
    const isHighConfidence = suggestion.score > 0.85;

    return (
        <Label
            htmlFor={suggestion.v3_item_id}
            className={cn(
                "flex items-start space-x-3 space-y-0 rounded-md border p-4 hover:bg-accent cursor-pointer transition-all",
                isSelected ? "border-primary ring-1 ring-primary bg-primary/5" : "bg-card"
            )}
        >
            <RadioGroupItem value={suggestion.v3_item_id} id={suggestion.v3_item_id} className="mt-1" />
            <div className="flex-1 space-y-1">
                <div className="flex items-center justify-between">
                    <p className="text-sm font-mono text-muted-foreground">{suggestion.v3_item_id}</p>
                    <Badge variant={isHighConfidence ? "default" : "secondary"}>
                        {confidence}% Confianza
                    </Badge>
                </div>
                <p className="font-medium leading-normal">{suggestion.v3_description}</p>

                {/* Optional context badges for chapter and subchapter */}
                {(suggestion.v3_chapter || suggestion.v3_subchapter) && (
                    <div className="flex flex-wrap gap-1 mt-1.5">
                        {suggestion.v3_chapter && (
                            <Badge variant="secondary" className="text-[10px] px-1.5 py-0 bg-blue-100 text-blue-800 hover:bg-blue-100 border-none">
                                {suggestion.v3_chapter}
                            </Badge>
                        )}
                        {suggestion.v3_subchapter && (
                            <Badge variant="secondary" className="text-[10px] px-1.5 py-0 bg-slate-100 text-slate-700 hover:bg-slate-100 border-none">
                                {suggestion.v3_subchapter}
                            </Badge>
                        )}
                    </div>
                )}

                {/* Multi-Signal Score Breakdown */}
                {suggestion.score_components && (
                    <div className="flex flex-wrap gap-1 mt-1.5">
                        <TooltipProvider>
                            {suggestion.score_components.rag_bonus > 0 && (
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Badge variant="secondary" className="text-[10px] px-1.5 py-0 bg-purple-100 text-purple-800 border-none cursor-help">
                                            🌟 Precedente (+{suggestion.score_components.rag_bonus.toFixed(2)})
                                        </Badge>
                                    </TooltipTrigger>
                                    <TooltipContent><p>Basado en el historial de mapeos (Feedback)</p></TooltipContent>
                                </Tooltip>
                            )}

                            {suggestion.score_components.id_bonus > 0 && (
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Badge variant="secondary" className="text-[10px] px-1.5 py-0 bg-emerald-100 text-emerald-800 border-none cursor-help">
                                            ID Afín (+{suggestion.score_components.id_bonus.toFixed(2)})
                                        </Badge>
                                    </TooltipTrigger>
                                    <TooltipContent><p>Similitud estructural del código de ítem</p></TooltipContent>
                                </Tooltip>
                            )}

                            {suggestion.score_components.spatial_boost > 0 && (
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Badge variant="secondary" className="text-[10px] px-1.5 py-0 bg-amber-100 text-amber-800 border-none cursor-help">
                                            Vecinos (+{suggestion.score_components.spatial_boost.toFixed(2)})
                                        </Badge>
                                    </TooltipTrigger>
                                    <TooltipContent><p>Comparación espacial cruzada entre V2 y V3</p></TooltipContent>
                                </Tooltip>
                            )}

                            {suggestion.score_components.unit_penalty > 0 && (
                                <Tooltip>
                                    <TooltipTrigger asChild>
                                        <Badge variant="destructive" className="text-[10px] px-1.5 py-0 cursor-help">
                                            Unidad Rara (-{suggestion.score_components.unit_penalty.toFixed(2)})
                                        </Badge>
                                    </TooltipTrigger>
                                    <TooltipContent><p>Penalización por discordancia de magnitudes</p></TooltipContent>
                                </Tooltip>
                            )}
                        </TooltipProvider>
                    </div>
                )}

                {/* Visual Diff / Reasoning */}
                <div className="text-xs text-muted-foreground mt-2 bg-muted p-2 rounded">
                    <span className="font-semibold text-primary">IA:</span> {suggestion.reasoning}
                </div>

                {/* Spatial Context Preview */}
                {(suggestion.prev_item || suggestion.next_item) && (
                    <div className="text-[10px] text-muted-foreground mt-2 flex gap-2 items-center">
                        <CornerDownRight className="h-3 w-3" />
                        <span>
                            Contexto:
                            {suggestion.prev_item && ` Prev[${suggestion.prev_item.id}]`}
                            {suggestion.next_item && ` Next[${suggestion.next_item.id}]`}
                        </span>
                    </div>
                )}
            </div>
        </Label>
    );
}
