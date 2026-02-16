'use client';

import { useState } from 'react';
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion"
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from '@/components/ui/tooltip';
import { Button } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Check, Edit, Folder, FolderOpen, Info, Layers } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';
import { Card, CardContent } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';

const boqDetailsData = {
  id: 'project-alpha',
  name: 'Project Alpha',
  chapters: [
    {
      id: 'chapter-1',
      name: 'Chapter 1: Civil Works',
      subchapters: [
        {
          id: 'subchapter-1-1',
          name: '1.1 Excavation',
          items: [
            {
              id: 'item-1-1-1',
              code: 'CIVIL.EXCAVATION.01',
              description: 'Bulk excavation in soft soil',
              unit: 'm³',
              quantity: 1200,
              unit_price: 15.5,
              total_price: 18600.0,
              suggestions: [
                  { 
                    v2_item_id: 'EXC-CIV-010', 
                    v2_description: 'Excavation of land for civil works.', 
                    v2_unit: 'm³',
                    score: 0.95, 
                    reasoning: 'Direct match for "excavation".',
                    neighbors: [
                        { id: 'EXC-CIV-009', desc: 'Site clearing and preparation' },
                        { id: 'EXC-CIV-011', desc: 'Rock excavation and blasting' }
                    ]
                  },
                  { 
                    v2_item_id: 'EARTHWORK-001', 
                    v2_description: 'General earthworks, including moving and processing soil.', 
                    v2_unit: 'm³',
                    score: 0.88, 
                    reasoning: 'Related term "earthworks".',
                    neighbors: [
                        { id: 'EARTHWORK-000', desc: 'Topsoil removal' },
                        { id: 'EARTHWORK-002', desc: 'Compaction and grading' }
                    ]
                  }
              ],
              bestMatch: 'EXC-CIV-010',
              status: 'confirmed' as const,
            },
            {
              id: 'item-1-1-2',
              code: 'CIVIL.BACKFILL.03',
              description: 'Backfill with approved material',
              unit: 'm³',
              quantity: 800,
              unit_price: 12.0,
              total_price: 9600.0,
              suggestions: [
                  { 
                    v2_item_id: 'BACKFILL.A', 
                    v2_description: 'Approved backfill material placement.', 
                    v2_unit: 'm³',
                    score: 0.99, 
                    reasoning: 'Keywords "backfill" and "approved" match.',
                    neighbors: [
                        { id: 'BACKFILL.PREP', desc: 'Subgrade preparation for fill' },
                        { id: 'BACKFILL.TEST', desc: 'Compaction testing and reports' }
                    ]
                  },
                  { 
                    v2_item_id: 'EARTHWORK-002', 
                    v2_description: 'Compacted fill material.', 
                    v2_unit: 'm³',
                    score: 0.85, 
                    reasoning: 'Related activity.',
                    neighbors: [
                        { id: 'EARTHWORK-001', desc: 'Soil movement' },
                        { id: 'EARTHWORK-003', desc: 'Embankment stabilization' }
                    ]
                  }
              ],
              bestMatch: 'BACKFILL.A',
              status: 'pending' as const,
            },
          ]
        },
      ]
    }
  ]
};

type Item = typeof boqDetailsData.chapters[0]['subchapters'][0]['items'][0];
type Suggestion = Item['suggestions'][0];

export default function BoQDetailPage({ params }: { params: { boqId: string } }) {
  const { toast } = useToast();
  const boqDetails = boqDetailsData;
  
  const [mappings, setMappings] = useState<Record<string, string>>(() => {
    const initialMappings: Record<string, string> = {};
    boqDetails.chapters.forEach(c => c.subchapters.forEach(s => s.items.forEach(i => {
      initialMappings[i.id] = i.bestMatch;
    })));
    return initialMappings;
  });

  const [statuses, setStatuses] = useState<Record<string, Item['status']>>(() => {
    const initialStatuses: Record<string, Item['status']> = {};
    boqDetails.chapters.forEach(c => c.subchapters.forEach(s => s.items.forEach(i => {
      initialStatuses[i.id] = i.status;
    })));
    return initialStatuses;
  });

  const handleMappingChange = (itemId: string, value: string) => {
    setMappings(prev => ({ ...prev, [itemId]: value }));
    if (statuses[itemId] === 'confirmed') {
        setStatuses(prev => ({...prev, [itemId]: 'pending'}));
    }
  };

  const handleConfirm = (item: Item) => {
    setStatuses(prev => ({ ...prev, [item.id]: 'confirmed' }));
    toast({
      title: 'Mapeo Confirmado',
      description: `Item ${item.code} mapeado a ${mappings[item.id]}.`,
      variant: 'accent',
    });
  };
  
  const handleEdit = (itemId: string) => {
    setStatuses(prev => ({ ...prev, [itemId]: 'pending' }));
  };

  const getStatusBadge = (status: Item['status']) => {
    switch (status) {
      case 'confirmed':
        return <Badge variant="accent">Confirmado</Badge>;
      case 'pending':
        return <Badge variant="secondary">Pendiente</Badge>;
      default:
        return <Badge>N/A</Badge>;
    }
  };

  const formatCurrency = (value: number) => new Intl.NumberFormat('es-ES', { style: 'currency', currency: 'EUR' }).format(value);

  return (
    <div className="flex flex-col gap-6">
      <div className='flex flex-col gap-2'>
        <h1 className="text-3xl font-bold tracking-tight">Revisión de BoQ: {boqDetails.name}</h1>
        <p className="text-muted-foreground">
            Revise, corrija y confirme los mapeos para cada item del BoQ (V3).
        </p>
      </div>

      <Card>
        <CardContent className="p-4">
        <TooltipProvider>
        <Accordion type="multiple" className="w-full" defaultValue={['chapter-1']}>
            {boqDetails.chapters.map(chapter => (
                <AccordionItem value={chapter.id} key={chapter.id}>
                    <AccordionTrigger className="text-lg font-semibold hover:no-underline">
                        <div className="flex items-center gap-2">
                           <FolderOpen className="h-5 w-5 text-primary" /> 
                           {chapter.name}
                        </div>
                    </AccordionTrigger>
                    <AccordionContent className="pl-4">
                        <Accordion type="multiple" className="w-full" defaultValue={['subchapter-1-1']}>
                            {chapter.subchapters.map(subchapter => (
                                <AccordionItem value={subchapter.id} key={subchapter.id} className="border-b-0">
                                    <AccordionTrigger className="hover:no-underline">
                                        <div className="flex items-center gap-2">
                                            <Folder className="h-5 w-5 text-secondary-foreground" />
                                            {subchapter.name}
                                        </div>
                                    </AccordionTrigger>
                                    <AccordionContent className="pl-6">
                                        <Table>
                                            <TableHeader>
                                                <TableRow>
                                                    <TableHead className="w-[15%]">Item (V3)</TableHead>
                                                    <TableHead className="w-[25%]">Descripción</TableHead>
                                                    <TableHead>Uds.</TableHead>
                                                    <TableHead>Cant.</TableHead>
                                                    <TableHead>P. Unit.</TableHead>
                                                    <TableHead className="w-[30%]">Sugerencia Mapeo (V2)</TableHead>
                                                    <TableHead className="text-right">Acciones</TableHead>
                                                </TableRow>
                                            </TableHeader>
                                            <TableBody>
                                                {subchapter.items.map(item => (
                                                    <TableRow key={item.id}>
                                                        <TableCell className="font-mono text-xs">{item.code}</TableCell>
                                                        <TableCell className="text-xs">{item.description}</TableCell>
                                                        <TableCell className="text-center">{item.unit}</TableCell>
                                                        <TableCell className="text-right">{item.quantity}</TableCell>
                                                        <TableCell className="text-right">{formatCurrency(item.unit_price)}</TableCell>
                                                        <TableCell>
                                                          {statuses[item.id] === 'confirmed' ? (
                                                              <div className="flex items-center gap-2">
                                                                  <span className="font-mono text-xs font-semibold">{mappings[item.id]}</span>
                                                                  {getStatusBadge(statuses[item.id])}
                                                              </div>
                                                          ) : (
                                                              <div className="flex flex-col gap-2">
                                                                  <Select 
                                                                      value={mappings[item.id]}
                                                                      onValueChange={(value) => handleMappingChange(item.id, value)}
                                                                  >
                                                                      <SelectTrigger>
                                                                          <SelectValue placeholder="Seleccione un mapeo" />
                                                                      </SelectTrigger>
                                                                      <SelectContent>
                                                                          {item.suggestions.map(suggestion => (
                                                                              <SelectItem key={suggestion.v2_item_id} value={suggestion.v2_item_id}>
                                                                                  <div className="flex items-center justify-between w-full">
                                                                                      <div className="flex-1 overflow-hidden">
                                                                                          <p className="font-mono text-xs truncate">{suggestion.v2_item_id}</p>
                                                                                          <p className="text-xs text-muted-foreground truncate">{suggestion.v2_description}</p>
                                                                                      </div>
                                                                                       <Tooltip delayDuration={200}>
                                                                                          <TooltipTrigger asChild>
                                                                                              <Button variant="ghost" size="icon" className="h-7 w-7 shrink-0" onClick={(e) => e.stopPropagation()}>
                                                                                                  <Info className="h-4 w-4" />
                                                                                              </Button>
                                                                                          </TooltipTrigger>
                                                                                          <TooltipContent className="max-w-md p-4 bg-popover shadow-xl border">
                                                                                              <div className="space-y-3">
                                                                                                  <div className="flex justify-between items-start">
                                                                                                      <h4 className="font-bold text-primary text-sm">{suggestion.v2_item_id}</h4>
                                                                                                      <Badge variant="accent">Score: {(suggestion.score * 100).toFixed(1)}%</Badge>
                                                                                                  </div>
                                                                                                  <p className="text-xs leading-relaxed">{suggestion.v2_description}</p>
                                                                                                  <div className="grid grid-cols-2 gap-2 text-[10px] text-muted-foreground">
                                                                                                      <div><span className="font-semibold">Unidad:</span> {suggestion.v2_unit}</div>
                                                                                                  </div>
                                                                                                  <Separator />
                                                                                                  <div className="space-y-1">
                                                                                                      <p className="font-semibold text-[10px] uppercase tracking-wider text-muted-foreground">Razonamiento AI</p>
                                                                                                      <p className="text-[11px] italic">"{suggestion.reasoning}"</p>
                                                                                                  </div>
                                                                                              </div>
                                                                                          </TooltipContent>
                                                                                      </Tooltip>
                                                                                  </div>
                                                                              </SelectItem>
                                                                          ))}
                                                                      </SelectContent>
                                                                  </Select>
                                                                  {(() => {
                                                                      const selectedSuggestion = item.suggestions.find(s => s.v2_item_id === mappings[item.id]);
                                                                      if (selectedSuggestion) {
                                                                          return (
                                                                              <div className="p-3 text-xs border rounded-md bg-muted/30 space-y-3">
                                                                                  <div>
                                                                                      <p className="font-semibold text-muted-foreground mb-1">Opción Seleccionada:</p>
                                                                                      <p className="font-mono font-bold text-primary text-sm">{selectedSuggestion.v2_item_id}</p>
                                                                                      <p className="text-muted-foreground">{selectedSuggestion.v2_description}</p>
                                                                                  </div>
                                                                                  
                                                                                  <Separator />
                                                                                  
                                                                                  <div className="space-y-2">
                                                                                      <div className="flex items-center gap-2 text-primary">
                                                                                          <Layers className="h-3 w-3" />
                                                                                          <p className="font-bold uppercase tracking-tighter text-[10px]">Contexto de Estructura (V2)</p>
                                                                                      </div>
                                                                                      <div className="space-y-1.5 border-l-2 border-primary/20 pl-2">
                                                                                          {selectedSuggestion.neighbors?.map((neighbor, idx) => (
                                                                                              <div key={idx} className="opacity-70 group hover:opacity-100 transition-opacity">
                                                                                                  <p className="font-mono text-[10px] text-primary/60">{neighbor.id}</p>
                                                                                                  <p className="text-[11px] truncate">{neighbor.desc}</p>
                                                                                                  {idx === 0 && <div className="h-2 w-px bg-primary/30 my-0.5 ml-1" />}
                                                                                              </div>
                                                                                          ))}
                                                                                      </div>
                                                                                  </div>
                                                                                  
                                                                                  <div className="pt-2">
                                                                                      <p className="text-[10px] text-muted-foreground italic"><span className="font-medium">Confianza:</span> { (selectedSuggestion.score * 100).toFixed(1) }%</p>
                                                                                  </div>
                                                                              </div>
                                                                          )
                                                                      }
                                                                      return null;
                                                                  })()}
                                                              </div>
                                                          )}
                                                        </TableCell>
                                                        <TableCell className="text-right">
                                                        {statuses[item.id] === 'confirmed' ? (
                                                            <Button variant="outline" size="sm" onClick={() => handleEdit(item.id)}>
                                                                <Edit className="mr-2 h-4 w-4" /> Editar
                                                            </Button>
                                                        ) : (
                                                            <Button size="sm" onClick={() => handleConfirm(item)}>
                                                                <Check className="mr-2 h-4 w-4" /> Confirmar
                                                            </Button>
                                                        )}
                                                        </TableCell>
                                                    </TableRow>
                                                ))}
                                            </TableBody>
                                        </Table>
                                    </AccordionContent>
                                </AccordionItem>
                            ))}
                        </Accordion>
                    </AccordionContent>
                </AccordionItem>
            ))}
        </Accordion>
        </TooltipProvider>
        </CardContent>
      </Card>
    </div>
  );
}
