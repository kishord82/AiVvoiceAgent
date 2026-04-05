import axios, { AxiosInstance, AxiosError } from 'axios';
import type {
  Tenant,
  CallSession,
  KnowledgeEntry,
  Provider,
  VoicePersona,
  UsageDailySummary,
  AuditLogEntry,
  ApiResponse,
  FeatureFlag,
} from '@/types';

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || 'http://localhost:8200/api/v1';

const client: AxiosInstance = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Add auth token to requests
client.interceptors.request.use((config) => {
  const token = typeof window !== 'undefined' ? localStorage.getItem('authToken') : null;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Handle errors
client.interceptors.response.use(
  (response) => response,
  (error: AxiosError) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('authToken');
      if (typeof window !== 'undefined') {
        window.location.href = '/auth/login';
      }
    }
    throw error;
  }
);

// Tenant endpoints
export const tenantApi = {
  list: async (): Promise<Tenant[]> => {
    const response = await client.get<ApiResponse<Tenant[]>>('/tenants');
    return response.data.data || [];
  },

  get: async (id: string): Promise<Tenant> => {
    const response = await client.get<ApiResponse<Tenant>>(`/tenants/${id}`);
    return response.data.data!;
  },

  create: async (data: Omit<Tenant, 'id' | 'createdAt' | 'updatedAt'>): Promise<Tenant> => {
    const response = await client.post<ApiResponse<Tenant>>('/tenants', data);
    return response.data.data!;
  },

  update: async (id: string, data: Partial<Tenant>): Promise<Tenant> => {
    const response = await client.patch<ApiResponse<Tenant>>(`/tenants/${id}`, data);
    return response.data.data!;
  },

  delete: async (id: string): Promise<void> => {
    await client.delete(`/tenants/${id}`);
  },
};

// Call session endpoints
export const sessionApi = {
  list: async (tenantId: string, params?: { status?: string; limit?: number }): Promise<CallSession[]> => {
    const response = await client.get<ApiResponse<CallSession[]>>(`/tenants/${tenantId}/sessions`, { params });
    return response.data.data || [];
  },

  get: async (tenantId: string, sessionId: string): Promise<CallSession> => {
    const response = await client.get<ApiResponse<CallSession>>(`/tenants/${tenantId}/sessions/${sessionId}`);
    return response.data.data!;
  },

  listActive: async (tenantId: string): Promise<CallSession[]> => {
    const response = await client.get<ApiResponse<CallSession[]>>(`/tenants/${tenantId}/sessions/active`);
    return response.data.data || [];
  },
};

// Knowledge endpoints
export const knowledgeApi = {
  list: async (tenantId: string, params?: { category?: string; intent?: string }): Promise<KnowledgeEntry[]> => {
    const response = await client.get<ApiResponse<KnowledgeEntry[]>>(`/tenants/${tenantId}/knowledge`, { params });
    return response.data.data || [];
  },

  get: async (tenantId: string, id: string): Promise<KnowledgeEntry> => {
    const response = await client.get<ApiResponse<KnowledgeEntry>>(`/tenants/${tenantId}/knowledge/${id}`);
    return response.data.data!;
  },

  create: async (tenantId: string, data: Omit<KnowledgeEntry, 'id' | 'createdAt' | 'updatedAt'>): Promise<KnowledgeEntry> => {
    const response = await client.post<ApiResponse<KnowledgeEntry>>(`/tenants/${tenantId}/knowledge`, data);
    return response.data.data!;
  },

  update: async (tenantId: string, id: string, data: Partial<KnowledgeEntry>): Promise<KnowledgeEntry> => {
    const response = await client.patch<ApiResponse<KnowledgeEntry>>(`/tenants/${tenantId}/knowledge/${id}`, data);
    return response.data.data!;
  },

  delete: async (tenantId: string, id: string): Promise<void> => {
    await client.delete(`/tenants/${tenantId}/knowledge/${id}`);
  },

  bulkImport: async (tenantId: string, entries: Omit<KnowledgeEntry, 'id' | 'createdAt' | 'updatedAt'>[]): Promise<{ imported: number }> => {
    const response = await client.post<ApiResponse<{ imported: number }>>(`/tenants/${tenantId}/knowledge/bulk-import`, { entries });
    return response.data.data!;
  },
};

// Provider endpoints
export const providerApi = {
  list: async (tenantId: string): Promise<Provider[]> => {
    const response = await client.get<ApiResponse<Provider[]>>(`/tenants/${tenantId}/providers`);
    return response.data.data || [];
  },

  get: async (tenantId: string, id: string): Promise<Provider> => {
    const response = await client.get<ApiResponse<Provider>>(`/tenants/${tenantId}/providers/${id}`);
    return response.data.data!;
  },

  create: async (tenantId: string, data: Omit<Provider, 'id' | 'createdAt'>): Promise<Provider> => {
    const response = await client.post<ApiResponse<Provider>>(`/tenants/${tenantId}/providers`, data);
    return response.data.data!;
  },

  update: async (tenantId: string, id: string, data: Partial<Provider>): Promise<Provider> => {
    const response = await client.patch<ApiResponse<Provider>>(`/tenants/${tenantId}/providers/${id}`, data);
    return response.data.data!;
  },

  delete: async (tenantId: string, id: string): Promise<void> => {
    await client.delete(`/tenants/${tenantId}/providers/${id}`);
  },
};

// Voice Persona endpoints
export const personaApi = {
  list: async (tenantId: string): Promise<VoicePersona[]> => {
    const response = await client.get<ApiResponse<VoicePersona[]>>(`/tenants/${tenantId}/personas`);
    return response.data.data || [];
  },

  get: async (tenantId: string, id: string): Promise<VoicePersona> => {
    const response = await client.get<ApiResponse<VoicePersona>>(`/tenants/${tenantId}/personas/${id}`);
    return response.data.data!;
  },

  create: async (tenantId: string, data: Omit<VoicePersona, 'id' | 'createdAt'>): Promise<VoicePersona> => {
    const response = await client.post<ApiResponse<VoicePersona>>(`/tenants/${tenantId}/personas`, data);
    return response.data.data!;
  },

  update: async (tenantId: string, id: string, data: Partial<VoicePersona>): Promise<VoicePersona> => {
    const response = await client.patch<ApiResponse<VoicePersona>>(`/tenants/${tenantId}/personas/${id}`, data);
    return response.data.data!;
  },

  delete: async (tenantId: string, id: string): Promise<void> => {
    await client.delete(`/tenants/${tenantId}/personas/${id}`);
  },
};

// Usage endpoints
export const usageApi = {
  getSummary: async (tenantId: string, date: string): Promise<UsageDailySummary | null> => {
    const response = await client.get<ApiResponse<UsageDailySummary | null>>(`/tenants/${tenantId}/usage/${date}`);
    return response.data.data || null;
  },

  listSummaries: async (tenantId: string, startDate: string, endDate: string): Promise<UsageDailySummary[]> => {
    const response = await client.get<ApiResponse<UsageDailySummary[]>>(`/tenants/${tenantId}/usage`, {
      params: { startDate, endDate },
    });
    return response.data.data || [];
  },
};

// Audit endpoints
export const auditApi = {
  list: async (tenantId: string, params?: { limit?: number; offset?: number; userId?: string }): Promise<AuditLogEntry[]> => {
    const response = await client.get<ApiResponse<AuditLogEntry[]>>(`/tenants/${tenantId}/audit`, { params });
    return response.data.data || [];
  },
};

// Feature flags endpoints
export const featureFlagApi = {
  list: async (): Promise<FeatureFlag[]> => {
    const response = await client.get<ApiResponse<FeatureFlag[]>>('/feature-flags');
    return response.data.data || [];
  },

  get: async (id: string): Promise<FeatureFlag> => {
    const response = await client.get<ApiResponse<FeatureFlag>>(`/feature-flags/${id}`);
    return response.data.data!;
  },

  update: async (id: string, data: Partial<FeatureFlag>): Promise<FeatureFlag> => {
    const response = await client.patch<ApiResponse<FeatureFlag>>(`/feature-flags/${id}`, data);
    return response.data.data!;
  },
};

// Supervisor commands
export const supervisorApi = {
  listen: async (tenantId: string, sessionId: string): Promise<void> => {
    await client.post(`/tenants/${tenantId}/sessions/${sessionId}/supervisor/listen`);
  },

  whisper: async (tenantId: string, sessionId: string, text: string): Promise<void> => {
    await client.post(`/tenants/${tenantId}/sessions/${sessionId}/supervisor/whisper`, { text });
  },

  pause: async (tenantId: string, sessionId: string): Promise<void> => {
    await client.post(`/tenants/${tenantId}/sessions/${sessionId}/supervisor/pause`);
  },

  takeover: async (tenantId: string, sessionId: string, reason: string): Promise<void> => {
    await client.post(`/tenants/${tenantId}/sessions/${sessionId}/supervisor/takeover`, { reason });
  },

  release: async (tenantId: string, sessionId: string): Promise<void> => {
    await client.post(`/tenants/${tenantId}/sessions/${sessionId}/supervisor/release`);
  },
};

export default client;
