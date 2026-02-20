'use client';

import {
    Accordion,
    AccordionContent,
    AccordionItem,
    AccordionTrigger
} from '@/components/ui/accordion';
import { Badge } from '@/components/ui/badge';
import { ItemMapping } from '@/types/job';
import { CheckCircle, AlertCircle, HelpCircle } from 'lucide-react';
import { cn } from '@/lib/utils';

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

interface JobHierarchyProps {
    mappings: ItemMapping[];
    selectedItemId?: string;
    onSelectItem: (item: ItemMapping) => void;
}

export function JobHierarchy({ mappings, selectedItemId, onSelectItem }: JobHierarchyProps) {
    const chapters = buildHierarchy(mappings);

    return (
        <div className="w-full h-full overflow-y-auto pr-2">
            <Accordion type="multiple" className="w-full">
                {chapters.map((chapter) => (
                    <AccordionItem key={chapter.id} value={chapter.id}>
                        <AccordionTrigger className="hover:no-underline py-2">
                            <span className="font-semibold text-sm truncate">{chapter.title}</span>
                        </AccordionTrigger>
                        <AccordionContent>
                            <div className="pl-4 border-l ml-2 space-y-1">
                                {Object.values(chapter.children).map((subchapter) => (
                                    <SubchapterNode
                                        key={subchapter.id}
                                        node={subchapter}
                                        selectedItemId={selectedItemId}
                                        onSelectItem={onSelectItem}
                                    />
                                ))}
                            </div>
                        </AccordionContent>
                    </AccordionItem>
                ))}
            </Accordion>
        </div>
    );
}

function SubchapterNode({ node, selectedItemId, onSelectItem }: {
    node: BoQHierarchyNode,
    selectedItemId?: string,
    onSelectItem: (item: ItemMapping) => void
}) {
    return (
        <Accordion type="single" collapsible className="w-full border-none">
            <AccordionItem value={node.id} className="border-none">
                <AccordionTrigger className="py-1 hover:no-underline">
                    <span className="text-xs font-medium text-muted-foreground">{node.title}</span>
                </AccordionTrigger>
                <AccordionContent>
                    <div className="flex flex-col gap-1 pl-2">
                        {node.items.map((item, idx) => {
                            const uniqueId = (item as any)._uid || item.v2_item_id || `idx-${idx}`;
                            return (
                                <div
                                    key={uniqueId}
                                    className={cn(
                                        "p-2 rounded-md cursor-pointer text-xs flex items-start gap-2 transition-colors",
                                        selectedItemId === uniqueId
                                            ? "bg-primary/10 border border-primary/20"
                                            : "hover:bg-muted"
                                    )}
                                    onClick={() => onSelectItem(item)}
                                >
                                    <StatusIcon mapping={item} />
                                    <div className="flex-1 min-w-0">
                                        <div className="font-mono text-[10px] text-muted-foreground">
                                            {item.v2_item_id}
                                        </div>
                                        <div className="truncate font-medium">
                                            {item.v2_description}
                                        </div>
                                    </div>
                                </div>
                            );
                        })}
                    </div>
                </AccordionContent>
            </AccordionItem>
        </Accordion>
    );
}

function StatusIcon({ mapping }: { mapping: ItemMapping }) {
    if (mapping.historical_match_used) return <CheckCircle className="h-3 w-3 text-green-500 mt-0.5" />;

    // Check confidence of top match
    const topScore = mapping.top_5_suggestions?.[0]?.score || 0;

    if (topScore > 0.85) return <CheckCircle className="h-3 w-3 text-blue-500 mt-0.5" />;
    if (topScore > 0.6) return <HelpCircle className="h-3 w-3 text-yellow-500 mt-0.5" />;
    return <AlertCircle className="h-3 w-3 text-red-500 mt-0.5" />;
}
