'use client';

import { useDataMode } from '@/contexts/data-mode-context';
import { Button } from '@/components/ui/button';
import {
    DropdownMenu,
    DropdownMenuContent,
    DropdownMenuItem,
    DropdownMenuTrigger,
    DropdownMenuLabel,
    DropdownMenuSeparator,
} from '@/components/ui/dropdown-menu';
import { Database, Sparkles, ChevronDown } from 'lucide-react';
import { Badge } from '@/components/ui/badge';

export function DataModeToggle() {
    const { mode, setMode, isDemo } = useDataMode();

    return (
        <DropdownMenu>
            <DropdownMenuTrigger asChild>
                <Button variant="outline" size="sm" className="gap-2">
                    {isDemo ? (
                        <>
                            <Sparkles className="h-4 w-4 text-purple-500" />
                            <span>Demo</span>
                        </>
                    ) : (
                        <>
                            <Database className="h-4 w-4 text-green-500" />
                            <span>Real</span>
                        </>
                    )}
                    <ChevronDown className="h-3 w-3 opacity-50" />
                </Button>
            </DropdownMenuTrigger>
            <DropdownMenuContent align="end" className="w-56">
                <DropdownMenuLabel>Data Source</DropdownMenuLabel>
                <DropdownMenuSeparator />

                <DropdownMenuItem
                    onClick={() => setMode('demo')}
                    className="cursor-pointer"
                >
                    <Sparkles className="mr-2 h-4 w-4 text-purple-500" />
                    <div className="flex-1">
                        <p className="font-medium">Demo Mode</p>
                        <p className="text-xs text-muted-foreground">
                            Mock data para demos
                        </p>
                    </div>
                    {isDemo && <Badge variant="accent" className="ml-2">Active</Badge>}
                </DropdownMenuItem>

                <DropdownMenuItem
                    onClick={() => setMode('real')}
                    className="cursor-pointer"
                >
                    <Database className="mr-2 h-4 w-4 text-green-500" />
                    <div className="flex-1">
                        <p className="font-medium">Real Mode</p>
                        <p className="text-xs text-muted-foreground">
                            Datos de la API
                        </p>
                    </div>
                    {!isDemo && <Badge variant="accent" className="ml-2">Active</Badge>}
                </DropdownMenuItem>
            </DropdownMenuContent>
        </DropdownMenu>
    );
}
