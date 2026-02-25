import axios from 'axios';
import { Job, BoQStructure } from '@/types/job';

// Backend API URL - configured via NEXT_PUBLIC_API_URL in .env.local
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';

const api = axios.create({
    baseURL: API_BASE_URL,
});

// Request interceptor to add the auth token header to requests
api.interceptors.request.use(
    (config) => {
        const token = localStorage.getItem('token');
        if (token) {
            config.headers['Authorization'] = `Bearer ${token}`;
        }
        return config;
    },
    (error) => {
        return Promise.reject(error);
    }
);

export default api;

export interface DetectedItem {
    id: string;
    detected: string;
    suggestions: string[];
}

export async function processBoqFile(fileV2: File, fileV3?: File, technology: string = "PV"): Promise<Job> {
    const formData = new FormData();
    formData.append('file_v2', fileV2);
    if (fileV3) {
        formData.append('file_v3', fileV3);
    }
    formData.append('technology', technology);

    const response = await api.post<Job>('/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
    });
    return response.data;
}

export async function getJobs(technology?: string): Promise<Job[]> {
    const params: any = {};
    if (technology && technology !== 'ALL') params.technology = technology;

    const response = await api.get<Job[]>('/jobs', { params });
    return response.data;
}

export async function getJobStatus(jobId: string): Promise<Job> {
    const response = await api.get<Job>(`/status/${jobId}`);
    return response.data;
}

export async function getJobResult(jobId: string): Promise<Blob> {
    // Returns the Excel file as a Blob
    const response = await api.get(`/result/${jobId}`, {
        responseType: 'blob'
    });
    return response.data;
}

export async function getJobReportConfig(jobId: string): Promise<BoQStructure> {
    // Fetches the JSON structure for the frontend UI
    // Note: The backend endpoint name might need adjustment based on implementation
    // Assuming we added /result/{job_id}/json earlier
    const response = await api.get<BoQStructure>(`/result/${jobId}/json`);
    return response.data;
}

export async function confirmBoqMappings(mappings: Record<string, string>): Promise<{ message: string }> {
    const response = await api.post('/confirm-mappings', { mappings });
    return response.data;
}

export async function deleteJob(jobId: string): Promise<void> {
    await api.delete(`/jobs/${jobId}`);
}

export async function updateJobTitle(jobId: string, title: string): Promise<{ message: string, new_title: string }> {
    const response = await api.patch(`/jobs/${jobId}/title`, { title });
    return response.data;
}

export async function reprocessJob(jobId: string, action: 'v2' | 'v3' | 'mapping' | 'excel'): Promise<{ message: string }> {
    const response = await api.post(`/jobs/${jobId}/reprocess`, { action });
    return response.data;
}
