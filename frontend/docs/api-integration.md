# API Integration Documentation

## Overview

The frontend communicates with the backend via RESTful API using Axios HTTP client. All API configuration is centralized in `src/lib/api.ts`.

## API Client Setup

### Configuration

**Location:** `src/lib/api.ts`

```typescript
import axios from 'axios';

export const API_BASE_URL = 'http://127.0.0.1:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
});

// Add auth token to all requests
api.interceptors.request.use((config) => {
  config.headers.Authorization = 'Bearer demo_token_123';
  return config;
});

export default api;
```

### Environment Configuration

Use environment variables for different environments:

**.env.local (Development):**
```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

**.env.production (Production):**
```env
NEXT_PUBLIC_API_URL=https://api.production.com
```

**Updated api.ts:**
```typescript
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000';
```

---

## Making API Calls

### GET Request

```typescript
import api from '@/lib/api';

async function fetchData() {
  try {
    const response = await api.get('/status/abc123');
    const data = response.data;
    return data;
  } catch (error) {
    console.error('API Error:', error);
    throw error;
  }
}
```

### POST Request

```typescript
import api from '@/lib/api';

async function submitFeedback(feedback: FeedbackSubmission) {
  try {
    const response = await api.post('/feedback/abc123', feedback);
    return response.data;
  } catch (error) {
    console.error('Submit Error:', error);
    throw error;
  }
}
```

### File Upload

```typescript
import api from '@/lib/api';

async function uploadFiles(fileV2: File, fileV3?: File) {
  const formData = new FormData();
  formData.append('file_v2', fileV2);
  if (fileV3) formData.append('file_v3', fileV3);
  formData.append('technology', 'PV');

  try {
    const response = await api.post('/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data'
      }
    });
    return response.data;
  } catch (error) {
    console.error('Upload Error:', error);
    throw error;
  }
}
```

---

## API Endpoints Reference

### Authentication

```typescript
// Get access token (not currently used - demo token hardcoded)
const loginResponse = await api.post('/token', {
  username: 'demo',
  password: 'demo123'
});
const token = loginResponse.data.access_token;
```

### File Processing

```typescript
// Upload files
const job = await api.post('/upload', formData);
// Returns: { id, status, technology, created_at, ...}

// Check job status
const status = await api.get(`/status/${jobId}`);
// Returns: { id, status, stage, progress, message }

// Get JSON result
const result = await api.get(`/result/${jobId}/json`);
// Returns: MappingReport object

// Download Excel
window.open(`${API_BASE_URL}/result/${jobId}`, '_blank');
```

### Feedback

```typescript
// Submit feedback
await api.post(`/feedback/${jobId}`, {
  job_id: jobId,
  corrections: [
    {
      v2_item_id: 'CIVIL.001',
      selected_v3_id: 'EXC-CIV-010',
      status: 'confirmed',
      comment: 'Correct match'
    }
  ]
});
```

---

## Error Handling

### Try-Catch Pattern

```typescript
async function fetchJobStatus(jobId: string) {
  try {
    const response = await api.get(`/status/${jobId}`);
    return response.data;
  } catch (err: any) {
    if (err.response) {
      // Server responded with error status
      console.error('Server Error:', err.response.data);
      console.error('Status:', err.response.status);
    } else if (err.request) {
      // Request made but no response
      console.error('Network Error:', err.request);
    } else {
      // Other errors
      console.error('Error:', err.message);
    }
    throw err;
  }
}
```

### Using Toast for User Feedback

```typescript
import { useToast } from '@/hooks/use-toast';

function MyComponent() {
  const { toast } = useToast();

  async function handleSubmit() {
    try {
      await api.post('/feedback/123', data);
      toast({
        title: 'Success',
        description: 'Feedback submitted successfully',
      });
    } catch (err: any) {
      toast({
        variant: 'destructive',
        title: 'Error',
        description: err.response?.data?.detail || 'Failed to submit',
      });
    }
  }
}
```

---

## Demo/Real Mode Integration

### Using useDataMode

```typescript
import { useDataMode } from '@/contexts/data-mode-context';
import { mockMappingReport } from '@/lib/mock-data';

function ReviewPage() {
  const { isDemo } = useDataMode();
  const [data, setData] = useState(null);

  useEffect(() => {
    async function loadData() {
      if (isDemo) {
        // Use mock data
        setData(mockMappingReport);
      } else {
        // Fetch from API
        const response = await api.get(`/result/${jobId}/json`);
        setData(response.data);
      }
    }
    loadData();
  }, [isDemo, jobId]);
}
```

### Conditional API Calls

```typescript
async function handleSave() {
  if (isDemo) {
    // Mock save
    await new Promise(resolve => setTimeout(resolve, 500));
    toast({
      title: 'Demo Mode',
      description: 'Data saved (not persisted)',
    });
  } else {
    // Real save
    await api.post(`/feedback/${jobId}`, feedback);
    toast({
      title: 'Success',
      description: 'Feedback saved',
    });
  }
}
```

---

## TypeScript Types

### API Response Types

**Location:** `src/types/mapping.ts`

```typescript
export interface V3Suggestion {
  id: string;
  description: string;
  unit?: string;
  quantity?: number;
  unit_price?: number;
  score: number;
  reasoning: string;
  source: 'LLM' | 'embedding';
  chapter?: string;
  subchapter?: string;
}

export interface MappingItem {
  v2_item_id: string;
  v2_description: string;
  best_match_v3_id?: string;
  top_5_suggestions: V3Suggestion[];
  selected_v3_id?: string;
  status: 'confirmed' | 'rejected' | 'pending';
  comment: string;
}

export interface MappingReport {
  project_title: string;
  mappings: MappingItem[];
}

export interface FeedbackSubmission {
  job_id: string;
  corrections: MappingCorrection[];
}

export interface MappingCorrection {
  v2_item_id: string;
  selected_v3_id?: string;
  status: string;
  comment?: string;
}
```

---

## Polling for Job Status

### Basic Polling

```typescript
import { useEffect, useState } from 'react';

function useJobStatus(jobId: string | null) {
  const [status, setStatus] = useState(null);

  useEffect(() => {
    if (!jobId) return;

    const interval = setInterval(async () => {
      try {
        const res = await api.get(`/status/${jobId}`);
        setStatus(res.data);

        if (res.data.status === 'completed' || res.data.status === 'failed') {
          clearInterval(interval);
        }
      } catch (err) {
        console.error('Polling error:', err);
      }
    }, 2000); // Poll every 2 seconds

    return () => clearInterval(interval);
  }, [jobId]);

  return status;
}
```

### Usage

```typescript
function ProcessPage() {
  const [jobId, setJobId] = useState<string | null>(null);
  const status = useJobStatus(jobId);

  return (
    <div>
      {status && (
        <div>
          <p>Stage: {status.stage}</p>
          <p>Progress: {status.progress}%</p>
          <Progress value={status.progress} />
        </div>
      )}
    </div>
  );
}
```

---

## Request Interceptors

### Adding Auth Token

```typescript
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});
```

### Adding Custom Headers

```typescript
api.interceptors.request.use((config) => {
  config.headers['X-Client-Version'] = '1.0.0';
  config.headers['X-Request-ID'] = uuidv4();
  return config;
});
```

---

## Response Interceptors

### Global Error Handling

```typescript
api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      // Redirect to login
      window.location.href = '/login';
    }
    return Promise.reject(error);
  }
);
```

---

## Best Practices

### 1. Centralize API Calls

Create service modules for different domains:

**services/job-service.ts:**
```typescript
import api from '@/lib/api';

export const jobService = {
  upload: (formData: FormData) => api.post('/upload', formData),
  getStatus: (jobId: string) => api.get(`/status/${jobId}`),
  getResult: (jobId: string) => api.get(`/result/${jobId}/json`),
};
```

**Usage:**
```typescript
import { jobService } from '@/services/job-service';

const job = await jobService.upload(formData);
```

### 2. Use React Query (Optional)

For better caching and state management:

```bash
npm install @tanstack/react-query
```

```typescript
import { useQuery } from '@tanstack/react-query';

function useJobStatus(jobId: string) {
  return useQuery({
    queryKey: ['job-status', jobId],
    queryFn: () => api.get(`/status/${jobId}`).then(res => res.data),
    refetchInterval: 2000,
    enabled: !!jobId,
  });
}
```

### 3. Type-Safe API Calls

```typescript
async function fetchData<T>(url: string): Promise<T> {
  const response = await api.get<T>(url);
  return response.data;
}

// Usage
const report = await fetchData<MappingReport>(`/result/${jobId}/json`);
```

### 4. Cancel Requests

```typescript
useEffect(() => {
  const controller = new AbortController();

  async function fetchData() {
    try {
      const response = await api.get('/data', {
        signal: controller.signal
      });
      setData(response.data);
    } catch (err) {
      if (axios.isCancel(err)) {
        console.log('Request canceled');
      }
    }
  }

  fetchData();

  return () => controller.abort();
}, []);
```

---

## Testing API Integration

### Mock API for Tests

```typescript
import axios from 'axios';
import MockAdapter from 'axios-mock-adapter';

const mock = new MockAdapter(axios);

mock.onGet('/status/123').reply(200, {
  id: '123',
  status: 'completed',
  progress: 100
});

// Run tests...
```

---

## Resources

- [Axios Documentation](https://axios-http.com/)
- [React Query](https://tanstack.com/query/latest)
- [Backend API Reference](../../backend/docs/api.md)
