'use client';

import React, { useState, useMemo, useRef } from 'react';
import { ItemMapping } from '@/types/job';
import { CheckCircle, AlertCircle, HelpCircle, ChevronRight, ChevronDown, Folder, FolderOpen } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useVirtualizer } from '@tanstack/react-virtual';

interface SubchapterNode {
    id: string;
    name: string;
    items: ItemMapping[];
}

interface ChapterNode {
    id: string;
    name: string;
    subchapters: Record<string, SubchapterNode>;
}

function buildV2Hierarchy(mappings: ItemMapping[]): ChapterNode[] {
    const chapters: Record<string, ChapterNode> = {};

    mappings.forEach(mapping => {
        let chapName = mapping.v2_chapter || 'General';
        let subName = mapping.v2_subchapter || 'General';

        if (!chapters[chapName]) {
            chapters[chapName] = { id: chapName, name: chapName, subchapters: {} };
        }

        if (!chapters[chapName].subchapters[subName]) {
            chapters[chapName].subchapters[subName] = { id: subName, name: subName, items: [] };
        }

        chapters[chapName].subchapters[subName].items.push(mapping);
    });

    return Object.values(chapters).sort((a, b) => a.name.localeCompare(b.name)).map(chap => {
        // Sort subchapters
        const sortedSubs = Object.values(chap.subchapters).sort((a, b) => a.name.localeCompare(b.name));
        const subDict: Record<string, SubchapterNode> = {};
        sortedSubs.forEach(s => subDict[s.id] = s);
        return { ...chap, subchapters: subDict };
    });
}

type VirtualRow =
    | { type: 'chapter', id: string, data: ChapterNode }
    | { type: 'subchapter', id: string, data: SubchapterNode, chapterId: string }
    | { type: 'item', id: string, data: ItemMapping, chapterId: string, subchapterId: string };

interface JobHierarchyProps {
    mappings: ItemMapping[];
    selectedItemId?: string;
    statuses?: Record<string, 'confirmed' | 'pending' | 'custom'>;
    currentMappings?: Record<string, string>;
    onSelectItem: (item: ItemMapping) => void;
}

export function JobHierarchy({ mappings, selectedItemId, statuses = {}, currentMappings = {}, onSelectItem }: JobHierarchyProps) {
    const chapters = useMemo(() => buildV2Hierarchy(mappings), [mappings]);

    // By default, expand all chapters and subchapters
    const [expandedChapters, setExpandedChapters] = useState<Set<string>>(new Set(chapters.map(c => c.id)));
    const [expandedSubchapters, setExpandedSubchapters] = useState<Set<string>>(new Set(
        chapters.flatMap(c => Object.values(c.subchapters).map(s => `${c.id}::${s.id}`))
    ));

    const toggleChapter = (id: string, e: React.MouseEvent) => {
        e.stopPropagation();
        setExpandedChapters(prev => {
            const next = new Set(prev);
            if (next.has(id)) next.delete(id);
            else next.add(id);
            return next;
        });
    };

    const toggleSubchapter = (chapterId: string, subId: string, e: React.MouseEvent) => {
        e.stopPropagation();
        const key = `${chapterId}::${subId}`;
        setExpandedSubchapters(prev => {
            const next = new Set(prev);
            if (next.has(key)) next.delete(key);
            else next.add(key);
            return next;
        });
    };

    const flatRows = useMemo<VirtualRow[]>(() => {
        const rows: VirtualRow[] = [];
        for (const chap of chapters) {
            rows.push({ type: 'chapter', id: chap.id, data: chap });
            if (expandedChapters.has(chap.id)) {
                for (const sub of Object.values(chap.subchapters)) {
                    rows.push({ type: 'subchapter', id: sub.id, data: sub, chapterId: chap.id });
                    const subKey = `${chap.id}::${sub.id}`;
                    if (expandedSubchapters.has(subKey)) {
                        for (const item of sub.items) {
                            const itemId = (item as any)._uid || item.v2_item_id;
                            rows.push({ type: 'item', id: itemId, data: item, chapterId: chap.id, subchapterId: sub.id });
                        }
                    }
                }
            }
        }
        return rows;
    }, [chapters, expandedChapters, expandedSubchapters]);

    const parentRef = useRef<HTMLDivElement>(null);

    const rowVirtualizer = useVirtualizer({
        count: flatRows.length,
        getScrollElement: () => parentRef.current,
        estimateSize: (index) => {
            const row = flatRows[index];
            if (row.type === 'chapter') return 40;
            if (row.type === 'subchapter') return 36;
            return 32; // item height - very compact
        },
        overscan: 20,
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
                                    className="flex items-center p-2 border-b cursor-pointer hover:bg-slate-50 transition-colors bg-slate-100/80 rounded-t-md text-sm font-bold text-slate-800"
                                    onClick={(e) => toggleChapter(row.id, e)}
                                >
                                    {expandedChapters.has(row.id) ? (
                                        <ChevronDown className="h-4 w-4 mr-2 text-primary shrink-0" />
                                    ) : (
                                        <ChevronRight className="h-4 w-4 mr-2 text-primary shrink-0" />
                                    )}
                                    <span className="truncate flex-1" title={row.data.name}>
                                        {row.data.name}
                                    </span>
                                </div>
                            )}

                            {row.type === 'subchapter' && (
                                <div
                                    className="flex items-center py-1.5 px-2 ml-4 border-b border-dashed border-slate-200 cursor-pointer hover:bg-slate-50 transition-colors bg-slate-50/50 text-xs font-semibold text-slate-700"
                                    onClick={(e) => toggleSubchapter(row.chapterId, row.id, e)}
                                >
                                    {expandedSubchapters.has(`${row.chapterId}::${row.id}`) ? (
                                        <FolderOpen className="h-3.5 w-3.5 mr-2 text-blue-500 shrink-0" />
                                    ) : (
                                        <Folder className="h-3.5 w-3.5 mr-2 text-blue-500 shrink-0" />
                                    )}
                                    <span className="truncate flex-1" title={row.data.name}>
                                        {row.data.name}
                                    </span>
                                </div>
                            )}

                            {row.type === 'item' && (
                                <div
                                    className={cn(
                                        "ml-8 py-1.5 px-2 cursor-pointer text-xs flex items-center gap-2 transition-colors border-l-2",
                                        selectedItemId === row.id
                                            ? "bg-primary/10 border-l-primary shadow-sm"
                                            : "border-l-transparent hover:bg-muted"
                                    )}
                                    onClick={() => onSelectItem(row.data)}
                                >
                                    <StatusIcon mapping={row.data} status={statuses[(row.data as any)._uid]} />
                                    <span className="font-mono text-[11px] truncate flex-1 text-slate-700" title={row.data.v2_item_id}>
                                        {row.data.v2_item_id}
                                    </span>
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
    if (status === 'confirmed') return <span title="Revisado / Confirmado"><CheckCircle className="h-4 w-4 text-green-500 shrink-0" /></span>;
    if (status === 'custom') return <span title="Revisado / Manual"><CheckCircle className="h-4 w-4 text-blue-500 shrink-0" /></span>;

    // Check confidence of top match for pending state
    const topScore = mapping.top_5_suggestions?.[0]?.score || 0;

    if (topScore > 0.85) return <span title="Pendiente (Alta Confianza)"><HelpCircle className="h-4 w-4 text-slate-300 shrink-0" /></span>;
    if (topScore > 0.6) return <span title="Pendiente (Confianza Media)"><HelpCircle className="h-4 w-4 text-yellow-500/50 shrink-0" /></span>;
    return <span title="Pendiente (Baja Confianza)"><AlertCircle className="h-4 w-4 text-red-500/50 shrink-0" /></span>;
}
