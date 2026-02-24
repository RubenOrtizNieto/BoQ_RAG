export type JobStatus = 'pending' | 'processing' | 'completed' | 'failed';

export type ProcessingStage =
    | 'upload'
    | 'converting_pdf'
    | 'extracting_text'
    | 'aligning_chapters'
    | 'vector_indexing'
    | 'mapping_items'
    | 'generating_report'
    | 'done';

export interface Job {
    id: string;
    status: JobStatus;
    stage: ProcessingStage;
    progress: number;
    message: string;
    created_at: string;
    result_path?: string;
    technology: string;
    error?: string;
    v2_file_name?: string;
    v3_file_name?: string;
    project_title?: string;
}

// --- BoQ Data Models (matching backend) ---

export interface NeighborContext {
    id: string;
    description: string;
    unit: string;
}

export interface MatchSuggestion {
    v3_item_id: string;
    v3_description: string;
    score: number;
    score_components?: {
        base_sim: number;
        dense_sim: number;
        norm_bm25: number;
        chapter_bonus: number;
        spatial_boost: number;
        id_bonus: number;
        rag_bonus: number;
        unit_penalty: number;
    };
    reasoning: string;
    source: string;
    prev_item?: NeighborContext;
    next_item?: NeighborContext;
    v3_chapter?: string;
    v3_subchapter?: string;
    thought_trace?: string;
    v3_full_item?: {
        unit: string;
        quantity: number;
        unit_price: number;
        notes?: string;
    }
}

export interface ItemMapping {
    v2_item_id: string;
    v2_description: string;
    v2_chapter?: string;
    v2_subchapter?: string;
    best_match_v3_id?: string;
    historical_match_used: boolean;
    global_rule_used: boolean;
    review_priority?: number; // Calculated on frontend or passed from backend
    top_5_suggestions: MatchSuggestion[];
    v2_full_item?: {
        unit: string;
        quantity: number;
        unit_price: number;
        notes?: string;
    };
    thought_trace?: string;
}

export interface BoQStructure {
    project_title: string;
    mappings: ItemMapping[];
}
