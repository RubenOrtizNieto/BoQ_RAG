'use client';

import React, { useState, useMemo, useRef } from 'react';
import { ItemMapping } from '@/types/job';
import { CheckCircle, AlertCircle, HelpCircle, ChevronRight, ChevronDown } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useVirtualizer } from '@tanstack/react-virtual';

// Helper to group mappings by Chapter -> Subchapter
interface BoQHierarchyNode {
    id: string; // chapter or subchapter name
    title: string;
    items: ItemMapping[];
    children: Record<string, BoQHierarchyNode>;
    type: 'chapter' | 'subchapter';
}

function buildHierarchy(mappings: ItemMapping[]): BoQHierarchyNode[] {
    const root: Record<string, BoQHierarchyNode> = {};

    mappings.forEach(mapping => {
        const chapter = (mapping as any).v2_chapter || (mapping.v2_full_item as any)?.chapter || "Sin Capítulo";
        const subchapter = (mapping as any).v2_subchapter || (mapping.v2_full_item as any)?.subchapter || "General";

        if (!root[chapter]) {
            root[chapter] = {
                id: chapter,
                title: chapter,
                items: [],
                children: {},
                type: 'chapter'
            };
        }

        if (!root[chapter].children[subchapter]) {
            root[chapter].children[subchapter] = {
                id: `${chapter}-${subchapter}`,
                title: subchapter,
                items: [],
                children: {},
                type: 'subchapter'
            };
        }

        root[chapter].children[subchapter].items.push(mapping);
    });

    return Object.values(root);
}

// Flattened row type for the virtualizer
type VirtualRow =
    | { type: 'chapter', id: string, data: BoQHierarchyNode }
    | { type: 'subchapter', id: string, data: BoQHierarchyNode, chapterId: string }
    | { type: 'item', id: string, data: ItemMapping, subchapterId: string, chapterId: string };

interface JobHierarchyProps {
    mappings: ItemMapping[];
    selectedItemId?: string;
    statuses?: Record<string, 'confirmed' | 'pending' | 'custom'>;
    onSelectItem: (item: ItemMapping) => void;
}

export function JobHierarchy({ mappings, selectedItemId, statuses = {}, onSelectItem }: JobHierarchyProps) {
    const chapters = useMemo(() => buildHierarchy(mappings), [mappings]);

    const [expandedChapters, setExpandedChapters] = useState<Set<string>>(new Set(chapters.map(c => c.id)));
    const [expandedSubchapters, setExpandedSubchapters] = useState<Set<string>>(new Set());

    const toggleChapter = (id: string) => {
        setExpandedChapters(prev => {
            const next = new Set(prev);
            if (next.has(id)) next.delete(id);
            else next.add(id);
            return next;
        });
    };

    const toggleSubchapter = (id: string) => {
        setExpandedSubchapters(prev => {
            const next = new Set(prev);
            if (next.has(id)) next.delete(id);
            else next.add(id);
            return next;
        });
    };

    const flatRows = useMemo<VirtualRow[]>(() => {
        const rows: VirtualRow[] = [];
        for (const chap of chapters) {
            rows.push({ type: 'chapter', id: chap.id, data: chap });
            if (expandedChapters.has(chap.id)) {
                for (const sub of Object.values(chap.children)) {
                    rows.push({ type: 'subchapter', id: sub.id, data: sub, chapterId: chap.id });
                    if (expandedSubchapters.has(sub.id)) {
                        for (const item of sub.items) {
                            const itemId = (item as any)._uid || item.v2_item_id;
                            rows.push({ type: 'item', id: itemId, data: item, subchapterId: sub.id, chapterId: chap.id });
                        }
                    }
                }
            }
        }
        return rows;
    }, [chapters, expandedChapters, expandedSubchapters]);

    // DOM ref for the scrollable container
    const parentRef = useRef<HTMLDivElement>(null);

    // Virtualizer instance
    const rowVirtualizer = useVirtualizer({
        count: flatRows.length,
        getScrollElement: () => parentRef.current,
        estimateSize: (index) => {
            const row = flatRows[index];
            if (row.type === 'chapter') return 40;
            if (row.type === 'subchapter') return 36;
            return 56; // item approx height
        },
        overscan: 10,
    });

    return (
        <div ref={parentRef} className="w-full h-full overflow-auto pr-2">
            <div
                style={{
                    height: `${rowVirtualizer.getTotalSize()}px`,
                    width: '100%',
                    position: 'relative',
                }}
            >
                {rowVirtualizer.getVirtualItems().map((virtualItem) => {
                    const row = flatRows[virtualItem.index];

                    return (
                        <div
                            key={virtualItem.key}
                            style={{
                                position: 'absolute',
                                top: 0,
                                left: 0,
                                width: '100%',
                                minHeight: `${virtualItem.size}px`,
                                transform: `translateY(${virtualItem.start}px)`,
                            }}
                        >
                            {row.type === 'chapter' && (
                                <div
                                    className="flex items-center p-2 font-semibold text-sm border-b cursor-pointer hover:bg-slate-50 transition-colors"
                                    onClick={() => toggleChapter(row.id)}
                                >
                                    {expandedChapters.has(row.id) ? (
                                        <ChevronDown className="h-4 w-4 mr-2 text-muted-foreground" />
                                    ) : (
                                        <ChevronRight className="h-4 w-4 mr-2 text-muted-foreground" />
                                    )}
                                    <span className="truncate">{row.data.title}</span>
                                </div>
                            )}

                            {row.type === 'subchapter' && (
                                <div
                                    className="flex items-center py-1.5 px-2 pl-6 text-xs font-medium text-muted-foreground cursor-pointer hover:bg-slate-50 transition-colors"
                                    onClick={() => toggleSubchapter(row.id)}
                                >
                                    {expandedSubchapters.has(row.id) ? (
                                        <ChevronDown className="h-4 w-4 mr-2" />
                                    ) : (
                                        <ChevronRight className="h-4 w-4 mr-2" />
                                    )}
                                    <span className="truncate">{row.data.title}</span>
                                </div>
                            )}

                            {row.type === 'item' && (
                                <div
                                    className={cn(
                                        "ml-10 p-2 mr-2 mb-1 rounded-md cursor-pointer text-xs flex items-start gap-2 transition-colors",
                                        selectedItemId === row.id
                                            ? "bg-primary/10 border border-primary/20"
                                            : "hover:bg-muted"
                                    )}
                                    onClick={() => onSelectItem(row.data)}
                                >
                                    <StatusIcon mapping={row.data} status={statuses[(row.data as any)._uid]} />
                                    <div className="flex-1 min-w-0">
                                        <div className="font-mono text-[10px] text-muted-foreground">
                                            {row.data.v2_item_id}
                                        </div>
                                        <div className="truncate font-medium">
                                            {row.data.v2_description}
                                        </div>
                                    </div>
                                </div>
                            )}
                        </div>
                    );
                })}
            </div>
        </div>
    );
}

function StatusIcon({ mapping, status }: { mapping: ItemMapping, status?: string }) {
    if (status === 'confirmed') return <CheckCircle className="h-4 w-4 text-green-500 mt-0.5" title="Confirmado" />;
    if (status === 'custom') return <CheckCircle className="h-4 w-4 text-blue-500 mt-0.5" title="Manual" />;

    // Check confidence of top match for pending state
    const topScore = mapping.top_5_suggestions?.[0]?.score || 0;

    if (topScore > 0.85) return <HelpCircle className="h-4 w-4 text-slate-300 mt-0.5" title="Pendiente (Alta Confianza)" />;
    if (topScore > 0.6) return <HelpCircle className="h-4 w-4 text-yellow-500/50 mt-0.5" title="Pendiente (Confianza Media)" />;
    return <AlertCircle className="h-4 w-4 text-red-500/50 mt-0.5" title="Pendiente (Baja Confianza)" />;
}
