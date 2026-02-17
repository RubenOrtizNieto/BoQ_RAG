import { MappingReport } from '@/types/mapping';

// ============================================================================
// Dashboard Mock Data
// ============================================================================

export const mockDashboardMetrics = {
    kpis: [
        { title: 'V3 Items', value: '10,450' },
        { title: 'V2 Items', value: '8,320' },
        { title: 'Confirmed Mappings', value: '75.4%' },
        { title: 'Total Suggestions', value: '45,123' }
    ],
    recentChanges: [
        { id: 1, user: 'Alice', item: 'W.CONMAN.692', action: 'Confirmed', timestamp: '2 mins ago' },
        { id: 2, user: 'Bob', item: 'ELEWOR.MCS_FO_010', action: 'Reviewed', timestamp: '15 mins ago' },
        { id: 3, user: 'Alice', item: 'W.METSTA.643', action: 'Suggestion Added', timestamp: '1 hour ago' },
        { id: 4, user: 'Charlie', item: 'CIVIL.EXCAVATION.01', action: 'Confirmed', timestamp: '3 hours ago' },
        { id: 5, user: 'Bob', item: 'MECH.PIPING.SUPPORT', action: 'Commented', timestamp: '5 hours ago' }
    ]
};

// ============================================================================
// Jobs List Mock Data
// ============================================================================

export const mockJobsList = [
    {
        id: 'mock-job-1',
        technology: 'PV',
        status: 'completed',
        stage: 'done',
        progress: 100,
        message: 'Proceso completado exitosamente',
        created_at: '2024-07-28T10:30:00Z',
        result_path: '/mock/results/job1.xlsx'
    },
    {
        id: 'mock-job-2',
        technology: 'Wind',
        status: 'completed',
        stage: 'done',
        progress: 100,
        message: 'Proceso completado exitosamente',
        created_at: '2024-07-27T14:20:00Z',
        result_path: '/mock/results/job2.xlsx'
    },
    {
        id: 'mock-job-3',
        technology: 'PV',
        status: 'processing',
        stage: 'mapping_items',
        progress: 65,
        message: 'Mapeando items V2 → V3...',
        created_at: '2024-07-28T16:45:00Z',
        result_path: null
    }
];

// ============================================================================
// Review V3 BoQs Mock Data
// ============================================================================

export const mockBoqsList = [
    {
        id: 'project-alpha',
        name: 'Project Alpha',
        items: 250,
        confirmed: 245,
        lastUpdate: '2024-07-28'
    },
    {
        id: 'project-beta',
        name: 'Project Beta',
        items: 1500,
        confirmed: 1250,
        lastUpdate: '2024-07-27'
    },
    {
        id: 'project-gamma',
        name: 'Project Gamma',
        items: 80,
        confirmed: 30,
        lastUpdate: '2024-07-25'
    }
];

// ============================================================================
// Mapping Report Mock Data (Complete Example)
// ============================================================================

export const mockMappingReport: MappingReport = {
    project_title: 'Demo Project - Solar PV Installation',
    mappings: [
        {
            v2_item_id: 'CIVIL.EXCAVATION.01',
            v2_description: 'Bulk excavation in soft soil',
            v2_full_item: {
                id: 'CIVIL.EXCAVATION.01',
                description: 'Bulk excavation in soft soil',
                unit: 'm³',
                quantity: 1200,
                unit_price: 15.5
            },
            best_match_v3_id: 'EXC-CIV-010',
            top_5_suggestions: [
                {
                    id: 'EXC-CIV-010',
                    description: 'Excavation of land for civil works',
                    unit: 'm³',
                    quantity: 1200,
                    unit_price: 15.5,
                    score: 0.95,
                    reasoning: 'Direct match for "excavation" with same unit and similar context',
                    source: 'LLM',
                    chapter: 'Civil Works',
                    subchapter: 'Excavation',
                    prev_neighbor: {
                        id: 'EXC-CIV-009',
                        description: 'Site clearing and preparation',
                        unit: 'm²',
                        chapter: 'Civil Works',
                        subchapter: 'Site Prep'
                    },
                    next_neighbor: {
                        id: 'EXC-CIV-011',
                        description: 'Rock excavation and blasting',
                        unit: 'm³',
                        chapter: 'Civil Works',
                        subchapter: 'Excavation'
                    }
                },
                {
                    id: 'EARTHWORK-001',
                    description: 'General earthworks, including moving and processing soil',
                    unit: 'm³',
                    quantity: 1000,
                    unit_price: 14.0,
                    score: 0.88,
                    reasoning: 'Related term "earthworks" encompasses excavation activities',
                    source: 'embedding',
                    chapter: 'Civil Works',
                    subchapter: 'Earthworks',
                    prev_neighbor: {
                        id: 'EARTHWORK-000',
                        description: 'Topsoil removal',
                        unit: 'm³',
                        chapter: 'Civil Works',
                        subchapter: 'Earthworks'
                    },
                    next_neighbor: {
                        id: 'EARTHWORK-002',
                        description: 'Compaction and grading',
                        unit: 'm³',
                        chapter: 'Civil Works',
                        subchapter: 'Earthworks'
                    }
                },
                {
                    id: 'SITE-PREP-005',
                    description: 'Site preparation including excavation',
                    unit: 'm²',
                    quantity: 800,
                    unit_price: 12.0,
                    score: 0.75,
                    reasoning: 'Includes excavation but broader scope',
                    source: 'embedding',
                    chapter: 'Civil Works',
                    subchapter: 'Site Preparation',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'FOUNDATION-EXC-01',
                    description: 'Foundation excavation',
                    unit: 'm³',
                    quantity: 500,
                    unit_price: 18.0,
                    score: 0.70,
                    reasoning: 'Specific type of excavation for foundations',
                    source: 'embedding',
                    chapter: 'Civil Works',
                    subchapter: 'Foundations',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'TRENCH-EXC-001',
                    description: 'Trench excavation for utilities',
                    unit: 'm',
                    quantity: 300,
                    unit_price: 22.0,
                    score: 0.65,
                    reasoning: 'Excavation but for specific purpose (trenches)',
                    source: 'LLM',
                    chapter: 'Civil Works',
                    subchapter: 'Utilities',
                    prev_neighbor: null,
                    next_neighbor: null
                }
            ],
            selected_v3_id: 'EXC-CIV-010',
            status: 'pending',
            comment: ''
        },
        {
            v2_item_id: 'CIVIL.BACKFILL.03',
            v2_description: 'Backfill with approved material',
            v2_full_item: {
                id: 'CIVIL.BACKFILL.03',
                description: 'Backfill with approved material',
                unit: 'm³',
                quantity: 800,
                unit_price: 12.0
            },
            best_match_v3_id: 'BACKFILL.A',
            top_5_suggestions: [
                {
                    id: 'BACKFILL.A',
                    description: 'Approved backfill material placement',
                    unit: 'm³',
                    quantity: 800,
                    unit_price: 12.0,
                    score: 0.99,
                    reasoning: 'Keywords "backfill" and "approved" match perfectly',
                    source: 'LLM',
                    chapter: 'Civil Works',
                    subchapter: 'Backfill',
                    prev_neighbor: {
                        id: 'BACKFILL.PREP',
                        description: 'Subgrade preparation for fill',
                        unit: 'm²',
                        chapter: 'Civil Works',
                        subchapter: 'Backfill'
                    },
                    next_neighbor: {
                        id: 'BACKFILL.TEST',
                        description: 'Compaction testing and reports',
                        unit: 'unit',
                        chapter: 'Civil Works',
                        subchapter: 'Quality Control'
                    }
                },
                {
                    id: 'EARTHWORK-002',
                    description: 'Compacted fill material',
                    unit: 'm³',
                    quantity: 750,
                    unit_price: 11.5,
                    score: 0.85,
                    reasoning: 'Related activity, backfill involves compacted fill',
                    source: 'embedding',
                    chapter: 'Civil Works',
                    subchapter: 'Earthworks',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'FILL-MAT-001',
                    description: 'Fill material supply and placement',
                    unit: 'm³',
                    quantity: 900,
                    unit_price: 10.0,
                    score: 0.80,
                    reasoning: 'General fill material, encompasses backfill',
                    source: 'embedding',
                    chapter: 'Civil Works',
                    subchapter: 'Materials',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'COMPACT-001',
                    description: 'Soil compaction',
                    unit: 'm³',
                    quantity: 600,
                    unit_price: 8.0,
                    score: 0.72,
                    reasoning: 'Related process typically done with backfill',
                    source: 'embedding',
                    chapter: 'Civil Works',
                    subchapter: 'Quality Control',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'GRAVEL-BACKFILL-01',
                    description: 'Gravel backfill',
                    unit: 'm³',
                    quantity: 400,
                    unit_price: 15.0,
                    score: 0.68,
                    reasoning: 'Specific type of backfill material',
                    source: 'LLM',
                    chapter: 'Civil Works',
                    subchapter: 'Backfill',
                    prev_neighbor: null,
                    next_neighbor: null
                }
            ],
            selected_v3_id: 'BACKFILL.A',
            status: 'confirmed',
            comment: 'Perfect match'
        },
        {
            v2_item_id: 'ELEC.CABLE.MV.001',
            v2_description: 'Medium voltage cable installation',
            v2_full_item: {
                id: 'ELEC.CABLE.MV.001',
                description: 'Medium voltage cable installation',
                unit: 'm',
                quantity: 2500,
                unit_price: 45.0
            },
            best_match_v3_id: 'ELEWOR.CABLE_MV_010',
            top_5_suggestions: [
                {
                    id: 'ELEWOR.CABLE_MV_010',
                    description: 'MV cable installation 11kV-33kV',
                    unit: 'm',
                    quantity: 2500,
                    unit_price: 45.0,
                    score: 0.97,
                    reasoning: 'Direct match for medium voltage cable installation',
                    source: 'LLM',
                    chapter: 'Electrical Works',
                    subchapter: 'MV Cabling',
                    prev_neighbor: {
                        id: 'ELEWOR.CABLE_MV_009',
                        description: 'Cable tray for MV',
                        unit: 'm',
                        chapter: 'Electrical Works',
                        subchapter: 'MV Cabling'
                    },
                    next_neighbor: {
                        id: 'ELEWOR.CABLE_MV_011',
                        description: 'Cable termination MV',
                        unit: 'unit',
                        chapter: 'Electrical Works',
                        subchapter: 'MV Cabling'
                    }
                },
                {
                    id: 'CABLE-INST-MV-001',
                    description: 'Medium voltage cable supply and installation',
                    unit: 'm',
                    quantity: 2000,
                    unit_price: 42.0,
                    score: 0.92,
                    reasoning: 'Very similar, includes supply',
                    source: 'embedding',
                    chapter: 'Electrical Works',
                    subchapter: 'Cables',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'POWER-CABLE-001',
                    description: 'Power cable installation',
                    unit: 'm',
                    quantity: 3000,
                    unit_price: 35.0,
                    score: 0.78,
                    reasoning: 'General power cable, may include MV',
                    source: 'embedding',
                    chapter: 'Electrical Works',
                    subchapter: 'Cables',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'HV-CABLE-001',
                    description: 'High voltage cable installation',
                    unit: 'm',
                    quantity: 1500,
                    unit_price: 65.0,
                    score: 0.65,
                    reasoning: 'Similar but higher voltage class',
                    source: 'embedding',
                    chapter: 'Electrical Works',
                    subchapter: 'HV Cabling',
                    prev_neighbor: null,
                    next_neighbor: null
                },
                {
                    id: 'LV-CABLE-001',
                    description: 'Low voltage cable installation',
                    unit: 'm',
                    quantity: 5000,
                    unit_price: 25.0,
                    score: 0.60,
                    reasoning: 'Similar but lower voltage class',
                    source: 'embedding',
                    chapter: 'Electrical Works',
                    subchapter: 'LV Cabling',
                    prev_neighbor: null,
                    next_neighbor: null
                }
            ],
            selected_v3_id: 'ELEWOR.CABLE_MV_010',
            status: 'pending',
            comment: ''
        }
    ]
};

// ============================================================================
// Process Page Mock Job
// ============================================================================

export const mockProcessJob = {
    id: 'mock-job-demo',
    status: 'processing' as 'processing' | 'completed' | 'pending' | 'failed',
    stage: 'mapping_items' as const,
    progress: 65,
    message: 'Mapeando items V2 → V3...',
    technology: 'PV',
    created_at: new Date().toISOString(),
    result_path: null,
    error: null
};

// Simulate progress updates for demo mode
export function createMockProgressSimulator(
    onUpdate: (job: typeof mockProcessJob) => void
) {
    const stages = [
        { stage: 'converting_pdf', progress: 10, message: 'Convirtiendo PDFs a texto...' },
        { stage: 'extracting_text', progress: 25, message: 'Extrayendo información de BoQs...' },
        { stage: 'aligning_chapters', progress: 40, message: 'Alineando capítulos V2 ↔ V3...' },
        { stage: 'vector_indexing', progress: 55, message: 'Creando índice de embeddings...' },
        { stage: 'mapping_items', progress: 75, message: 'Mapeando items V2 → V3...' },
        { stage: 'generating_report', progress: 90, message: 'Generando reporte final...' },
        { stage: 'done', progress: 100, message: 'Proceso completado exitosamente' }
    ];

    let currentStageIndex = 0;

    const interval = setInterval(() => {
        if (currentStageIndex >= stages.length) {
            clearInterval(interval);
            return;
        }

        const currentStage = stages[currentStageIndex];
        onUpdate({
            ...mockProcessJob,
            stage: currentStage.stage as any,
            progress: currentStage.progress,
            message: currentStage.message,
            status: currentStage.stage === 'done' ? 'completed' : 'processing'
        });

        currentStageIndex++;
    }, 2000); // Update every 2 seconds

    return () => clearInterval(interval);
}
