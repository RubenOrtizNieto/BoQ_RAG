'use client';

import { useDataMode } from '@/contexts/data-mode-context';
import { Badge } from '@/components/ui/badge';
import { Sparkles } from 'lucide-react';

export function ModeBadge() {
    const { mode } = useDataMode();

    if (mode === 'demo') {
        return (
            <Badge variant="secondary" className="gap-1">
                <Sparkles className="h-3 w-3" />
                Demo Data
            </Badge>
        );
    }

    return null; // Don't show badge in real mode
}
