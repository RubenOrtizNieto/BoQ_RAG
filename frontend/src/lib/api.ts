import axios from 'axios';

export const API_BASE_URL = 'http://127.0.0.1:8000';

const api = axios.create({
    baseURL: API_BASE_URL, // Python FastAPI backend
});

// Request interceptor to add the auth token header to requests
api.interceptors.request.use(
    (config) => {
        const token = localStorage.getItem('token');
        if (token) {
            config.headers['Authorization'] = `Bearer dev-static-secret-token`;
        } else {
            // Fallback for dev if no token in storage (though login sets it)
            config.headers['Authorization'] = `Bearer dev-static-secret-token`;
        }
        return config;
    },
    (error) => {
        Promise.reject(error);
    }
);



export default api;

export interface DetectedItem {
    id: string;
    detected: string;
    suggestions: string[];
}

export async function processBoqFile(file: File): Promise<DetectedItem[]> {
    const formData = new FormData();
    formData.append('file', file);

    const response = await api.post('/process-boq', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
    });
    return response.data;
}

export async function confirmBoqMappings(mappings: Record<string, string>): Promise<{ message: string }> {
    const response = await api.post('/confirm-mappings', { mappings });
    return response.data;
}
