'use client';

import { useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { RadioGroup, RadioGroupItem } from '@/components/ui/radio-group';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { ChevronDown, ChevronUp, Info } from 'lucide-react';
import { V3Suggestion } from '@/types/mapping';
import {
    Collapsible,
    CollapsibleContent,
    CollapsibleTrigger,
} from '@/components/ui/collapsible';

interface SuggestionCardProps {
    suggestion: V3Suggestion;
    index: number;
    isSelected: boolean;
    onSelect: () => void;
}

export function SuggestionCard({ suggestion, index, isSelected, onSelect }: SuggestionCardProps) {
    const [isOpen, setIsOpen] = useState(false);

    const getScoreColor = (score: number) => {
        if (score >= 0.9) return 'bg-green-100 text-green-800 border-green-300';
        if (score >= 0.7) return 'bg-yellow-100 text-yellow-800 border-yellow-300';
        return 'bg-red-100 text-red-800 border-red-300';
    };

    const getScoreBadge = (score: number) => {
        if (score >= 0.9) return 'default';
        if (score >= 0.7) return 'secondary';
        return 'destructive';
    };

    return (
        <div className={`border rounded-lg p-4 transition-all ${isSelected ? 'ring-2 ring-primary bg-primary/5' : 'hover:bg-accent/50'}`}>
            <div className="flex items-start gap-3">
                <RadioGroupItem value={suggestion.id} id={`sug-${index}`} onClick={onSelect} />
                <div className="flex-1 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                        <Label htmlFor={`sug-${index}`} className="text-sm font-semibold cursor-pointer">
                            Sugerencia {index + 1}
                        </Label>
                        <div className="flex items-center gap-2">
                            <Badge variant={getScoreBadge(suggestion.score)} className="text-xs">
                                {(suggestion.score * 100).toFixed(1)}%
                            </Badge>
                            <Badge variant="outline" className="text-xs">{suggestion.source}</Badge>
                        </div>
                    </div>

                    <div className="text-sm space-y-1">
                        <div className="font-mono text-xs text-muted-foreground">{suggestion.id}</div>
                        <div className="font-medium">{suggestion.description}</div>
                        <div className="text-xs text-muted-foreground">
                            {suggestion.unit} | QTY: {suggestion.quantity} | UP: {suggestion.unit_price}
                        </div>
                        {suggestion.chapter && (
                            <div className="text-xs text-muted-foreground">
                                📍 {suggestion.chapter} - {suggestion.subchapter}
                            </div>
                        )}
                    </div>

                    <div className="bg-muted/50 p-2 rounded text-xs italic">
                        {suggestion.reasoning}
                    </div>

                    {(suggestion.prev_neighbor || suggestion.next_neighbor) && (
                        <Collapsible open={isOpen} onOpenChange={setIsOpen}>
                            <CollapsibleTrigger asChild>
                                <Button variant="ghost" size="sm" className="w-full justify-between text-xs">
                                    <span className="flex items-center gap-1">
                                        <Info className="h-3 w-3" />
                                        Ver elementos cercanos
                                    </span>
                                    {isOpen ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                                </Button>
                            </CollapsibleTrigger>
                            <CollapsibleContent className="space-y-2 mt-2">
                                {suggestion.prev_neighbor && (
                                    <div className="bg-blue-50 p-2 rounded text-xs border border-blue-200">
                                        <div className="font-semibold text-blue-900">⬆️ Elemento Anterior</div>
                                        <div className="font-mono text-blue-700">{suggestion.prev_neighbor.id}</div>
                                        <div className="text-blue-800">{suggestion.prev_neighbor.description}</div>
                                        <div className="text-blue-600">{suggestion.prev_neighbor.unit}</div>
                                    </div>
                                )}
                                {suggestion.next_neighbor && (
                                    <div className="bg-purple-50 p-2 rounded text-xs border border-purple-200">
                                        <div className="font-semibold text-purple-900">⬇️ Elemento Posterior</div>
                                        <div className="font-mono text-purple-700">{suggestion.next_neighbor.id}</div>
                                        <div className="text-purple-800">{suggestion.next_neighbor.description}</div>
                                        <div className="text-purple-600">{suggestion.next_neighbor.unit}</div>
                                    </div>
                                )}
                            </CollapsibleContent>
                        </Collapsible>
                    )}
                </div>
            </div>
        </div>
    );
}
