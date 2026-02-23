'use client';

import React, { useState, useMemo, useRef } from 'react';
import { ItemMapping } from '@/types/job';
import { CheckCircle, AlertCircle, HelpCircle, ChevronRight, ChevronDown, Layers } from 'lucide-react';
import { cn } from '@/lib/utils';
import { useVirtualizer } from '@tanstack/react-virtual';

// V3-centric grouping
interface V3GroupNode {
    v3Id: string;
    description: string;
    items: ItemMapping[];
}

function buildV3Hierarchy(mappings: ItemMapping[], statuses: Record<string, string>, mappingsSelected: Record<string, string>): V3GroupNode[] {
    const groups: Record<string, V3GroupNode> = {};
    const unmappedGroupId = "SIN_ASIGNAR";

    mappings.forEach(mapping => {
        const uid = (mapping as any)._uid;
        // Find the current selected v3 id from state, or default to best match
        let targetV3 = mappingsSelected[uid] || mapping.best_match_v3_id || unmappedGroupId;

        // If pending with no best match, it's unmapped.
        if (!targetV3) {
            targetV3 = unmappedGroupId;
        }

        if (!groups[targetV3]) {
            // Attempt to find description for header
            let desc = targetV3 === unmappedGroupId ? "Ítems sin sugerencia V3" : "Cluster V3";
            if (targetV3 !== unmappedGroupId && mapping.top_5_suggestions) {
                const matchSug = mapping.top_5_suggestions.find(s => s.v3_item_id === targetV3);
                if (matchSug) desc = matchSug.v3_description;
            }

            groups[targetV3] = {
                v3Id: targetV3,
                description: desc,
                items: []
            };
        }
        groups[targetV3].items.push(mapping);
    });

    // Sort: Defined ones first, unassigned last
    return Object.values(groups).sort((a, b) => {
        if (a.v3Id === unmappedGroupId) return 1;
        if (b.v3Id === unmappedGroupId) return -1;
        return a.v3Id.localeCompare(b.v3Id);
    });
}

// Flattened row type
type VirtualRow =
    | { type: 'v3_group', id: string, data: V3GroupNode }
    | { type: 'item', id: string, data: ItemMapping, groupId: string };

interface JobHierarchyProps {
    mappings: ItemMapping[];
    selectedItemId?: string;
    statuses?: Record<string, 'confirmed' | 'pending' | 'custom'>;
    currentMappings?: Record<string, string>;
    onSelectItem: (item: ItemMapping) => void;
}

export function JobHierarchy({ mappings, selectedItemId, statuses = {}, currentMappings = {}, onSelectItem }: JobHierarchyProps) {
    const groups = useMemo(() => buildV3Hierarchy(mappings, statuses, currentMappings), [mappings, statuses, currentMappings]);

    // By default, expand all groups
    const [expandedGroups, setExpandedGroups] = useState<Set<string>>(new Set(groups.map(g => g.v3Id)));

    const toggleGroup = (id: string) => {
        setExpandedGroups(prev => {
            const next = new Set(prev);
            if (next.has(id)) next.delete(id);
            else next.add(id);
            return next;
        });
    };

    const flatRows = useMemo<VirtualRow[]>(() => {
        const rows: VirtualRow[] = [];
        for (const grp of groups) {
            rows.push({ type: 'v3_group', id: grp.v3Id, data: grp });
            if (expandedGroups.has(grp.v3Id)) {
                for (const item of grp.items) {
                    const itemId = (item as any)._uid || item.v2_item_id;
                    rows.push({ type: 'item', id: itemId, data: item, groupId: grp.v3Id });
                }
            }
        }
        return rows;
    }, [groups, expandedGroups]);

    const parentRef = useRef<HTMLDivElement>(null);

    const rowVirtualizer = useVirtualizer({
        count: flatRows.length,
        getScrollElement: () => parentRef.current,
        estimateSize: (index) => {
            const row = flatRows[index];
            if (row.type === 'v3_group') return 48; // group header
            return 60; // item approx height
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
                            {row.type === 'v3_group' && (
                                <div
                                    className="flex flex-col p-2 border-b cursor-pointer hover:bg-slate-50 transition-colors bg-slate-100/50 mt-1 rounded-t-md"
                                    onClick={() => toggleGroup(row.id)}
                                >
                                    <div className="flex items-center font-semibold text-sm text-slate-800">
                                        {expandedGroups.has(row.id) ? (
                                            <ChevronDown className="h-4 w-4 mr-2 text-primary" />
                                        ) : (
                                            <ChevronRight className="h-4 w-4 mr-2 text-primary" />
                                        )}
                                        <Layers className="h-4 w-4 mr-2 text-slate-500 hidden sm:block" />
                                        <span className="break-words whitespace-normal flex-1">{row.id === "SIN_ASIGNAR" ? "Sin Sugerencia Activa" : row.id}</span>
                                        <span className="text-xs bg-slate-200 text-slate-600 px-2 py-0.5 rounded-full ml-2 shrink-0">
                                            {row.data.items.length} ítems
                                        </span>
                                    </div>
                                    <div className="text-[10px] text-muted-foreground ml-8 break-words whitespace-normal pr-2">
                                        {row.data.description}
                                    </div>
                                </div>
                            )}

                            {row.type === 'item' && (
                                <div
                                    className={cn(
                                        "ml-4 p-2 mr-2 mb-1 rounded-md cursor-pointer text-xs flex items-start gap-2 transition-colors border-l-2",
                                        selectedItemId === row.id
                                            ? "bg-primary/10 border-l-primary"
                                            : "border-l-transparent hover:bg-muted"
                                    )}
                                    onClick={() => onSelectItem(row.data)}
                                >
                                    <StatusIcon mapping={row.data} status={statuses[(row.data as any)._uid]} />
                                    <div className="flex-1 min-w-0">
                                        <div className="font-mono text-[10px] text-muted-foreground flex justify-between">
                                            <span>{row.data.v2_item_id}</span>
                                            {row.data.v2_full_item?.quantity && <span className="font-semibold text-slate-500">{row.data.v2_full_item.quantity}{row.data.v2_full_item.unit}</span>}
                                        </div>
                                        <div className="font-medium text-slate-700 break-words whitespace-normal mt-1 leading-tight">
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
    if (status === 'confirmed') return <CheckCircle className="h-4 w-4 text-green-500 mt-0.5 shrink-0" title="Confirmado" />;
    if (status === 'custom') return <CheckCircle className="h-4 w-4 text-blue-500 mt-0.5 shrink-0" title="Manual" />;

    // Check confidence of top match for pending state
    const topScore = mapping.top_5_suggestions?.[0]?.score || 0;

    if (topScore > 0.85) return <HelpCircle className="h-4 w-4 text-slate-300 mt-0.5 shrink-0" title="Pendiente (Alta Confianza)" />;
    if (topScore > 0.6) return <HelpCircle className="h-4 w-4 text-yellow-500/50 mt-0.5 shrink-0" title="Pendiente (Confianza Media)" />;
    return <AlertCircle className="h-4 w-4 text-red-500/50 mt-0.5 shrink-0" title="Pendiente (Baja Confianza)" />;
}
