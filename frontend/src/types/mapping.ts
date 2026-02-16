// TypeScript interfaces for mapping review data

export interface V2Item {
    id: string;
    description: string;
    unit: string;
    quantity: number;
    unit_price: number;
}

export interface NeighborItem {
    id: string;
    description: string;
    unit: string;
    chapter?: string;
    subchapter?: string;
}

export interface V3Suggestion {
    id: string;
    description: string;
    unit: string;
    quantity: number;
    unit_price: number;
    score: number;
    reasoning: string;
    source: 'LLM' | 'embedding';
    chapter: string;
    subchapter: string;
    prev_neighbor?: NeighborItem | null;
    next_neighbor?: NeighborItem | null;
}

export interface MappingItem {
    v2_item_id: string;
    v2_description: string;
    v2_full_item?: V2Item;
    best_match_v3_id: string | null;
    top_5_suggestions: V3Suggestion[];

    // UI state (not from backend)
    selected_v3_id: string | null;
    status: 'pending' | 'confirmed' | 'rejected' | 'custom';
    comment?: string;
}

export interface MappingReport {
    project_title: string;
    mappings: MappingItem[];
}

// For API submission
export interface MappingCorrection {
    v2_item_id: string;
    selected_v3_id: string | null;
    status: 'confirmed' | 'rejected' | 'custom' | 'pending';
    comment?: string;
    custom_v3_id?: string;
}

export interface FeedbackSubmission {
    job_id: string;
    corrections: MappingCorrection[];
    submitted_at?: string;
}
