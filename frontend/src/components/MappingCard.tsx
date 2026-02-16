'use client';

import { useState } from 'react';
import { Card, CardContent } from '@/components/ui/card';
import { RadioGroup } from '@/components/ui/radio-group';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { CheckCircle2, XCircle, MessageSquare } from 'lucide-react';
import { MappingItem } from '@/types/mapping';
import { SuggestionCard } from './SuggestionCard';

interface MappingCardProps {
    mapping: MappingItem;
    onStatusChange: (status: MappingItem['status']) => void;
    onSelectionChange: (v3_id: string | null) => void;
    onCommentChange: (comment: string) => void;
}

export function MappingCard({ mapping, onStatusChange, onSelectionChange, onCommentChange }: MappingCardProps) {
    const [showComment, setShowComment] = useState(false);

    const handleRadioChange = (value: string) => {
        if (value === 'none') {
            onSelectionChange(null);
            onStatusChange('rejected');
        } else {
            onSelectionChange(value);
            onStatusChange('confirmed');
        }
    };

    return (
        <Card className="w-full">
            <CardContent className="pt-6 space-y-4">
                <div className="bg-slate-50 p-4 rounded-lg border border-slate-200">
                    <div className="flex items-center justify-between mb-2">
                        <h3 className="text-sm font-semibold text-slate-700">Ítem V2 (Legacy)</h3>
                        <Badge variant={
                            mapping.status === 'confirmed' ? 'default' :
                                mapping.status === 'rejected' ? 'destructive' :
                                    'secondary'
                        }>
                            {mapping.status}
                        </Badge>
                    </div>
                    <div className="space-y-1">
                        <div className="font-mono text-xs text-slate-600">{mapping.v2_item_id}</div>
                        <div className="font-medium text-sm">{mapping.v2_description}</div>
                        {mapping.v2_full_item && (
                            <div className="text-xs text-slate-500">
                                {mapping.v2_full_item.unit} | QTY: {mapping.v2_full_item.quantity} | UP: {mapping.v2_full_item.unit_price}
                            </div>
                        )}
                    </div>
                </div>

                <div className="space-y-3">
                    <h4 className="text-sm font-semibold text-slate-700">Selecciona el mejor mapeo:</h4>
                    <RadioGroup value={mapping.selected_v3_id || 'none'} onValueChange={handleRadioChange}>
                        {mapping.top_5_suggestions.slice(0, 3).map((suggestion, index) => (
                            <SuggestionCard
                                key={suggestion.id}
                                suggestion={suggestion}
                                index={index}
                                isSelected={mapping.selected_v3_id === suggestion.id}
                                onSelect={() => handleRadioChange(suggestion.id)}
                            />
                        ))}

                        <div className="border rounded-lg p-3 hover:bg-accent/50 cursor-pointer" onClick={() => handleRadioChange('none')}>
                            <div className="flex items-center gap-2">
                                <input type="radio" id="none" value="none" checked={mapping.selected_v3_id === null} readOnly />
                                <Label htmlFor="none" className="cursor-pointer flex items-center gap-2">
                                    <XCircle className="h-4 w-4 text-muted-foreground" />
                                    <span>Ninguna de las anteriores (rechazar)</span>
                                </Label>
                            </div>
                        </div>
                    </RadioGroup>
                </div>

                <div className="space-y-2">
                    {!showComment ? (
                        <Button
                            variant="outline"
                            size="sm"
                            onClick={() => setShowComment(true)}
                            className="w-full"
                        >
                            <MessageSquare className="h-4 w-4 mr-2" />
                            Agregar comentario
                        </Button>
                    ) : (
                        <div className="space-y-2">
                            <Label htmlFor="comment" className="text-xs">Comentarios o notas:</Label>
                            <Textarea
                                id="comment"
                                placeholder="Escribe tus observaciones aquí..."
                                value={mapping.comment || ''}
                                onChange={(e) => onCommentChange(e.target.value)}
                                rows={3}
                                className="text-sm"
                            />
                        </div>
                    )}
                </div>

                <div className="flex gap-2 pt-2">
                    <Button
                        size="sm"
                        onClick={() => {
                            if (mapping.top_5_suggestions[0]) {
                                handleRadioChange(mapping.top_5_suggestions[0].id);
                            }
                        }}
                        variant="outline"
                        disabled={!mapping.top_5_suggestions[0] || mapping.top_5_suggestions[0].score < 0.9}
                    >
                        <CheckCircle2 className="h-3 w-3 mr-1" />
                        Confirmar #1
                    </Button>
                    <Button
                        size="sm"
                        onClick={() => handleRadioChange('none')}
                        variant="outline"
                    >
                        <XCircle className="h-3 w-3 mr-1" />
                        Rechazar todas
                    </Button>
                </div>
            </CardContent>
        </Card>
    );
}
