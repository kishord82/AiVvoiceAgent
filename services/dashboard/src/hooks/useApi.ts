'use client';

import { useQuery, useMutation, useQueryClient, UseQueryResult, UseMutationResult } from '@tanstack/react-query';
import type {
  Tenant,
  CallSession,
  KnowledgeEntry,
  Provider,
  VoicePersona,
  UsageDailySummary,
  AuditLogEntry,
} from '@/types';
import * as api from '@/lib/api';

// Tenants
export function useTenants(): UseQueryResult<Tenant[], Error> {
  return useQuery({
    queryKey: ['tenants'],
    queryFn: () => api.tenantApi.list(),
    staleTime: 5 * 60 * 1000, // 5 minutes
  });
}

export function useTenant(id: string): UseQueryResult<Tenant, Error> {
  return useQuery({
    queryKey: ['tenants', id],
    queryFn: () => api.tenantApi.get(id),
    staleTime: 5 * 60 * 1000,
  });
}

export function useCreateTenant(): UseMutationResult<Tenant, Error, Omit<Tenant, 'id' | 'createdAt' | 'updatedAt'>> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data) => api.tenantApi.create(data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['tenants'] });
    },
  });
}

export function useUpdateTenant(): UseMutationResult<Tenant, Error, { id: string; data: Partial<Tenant> }> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, data }) => api.tenantApi.update(id, data),
    onSuccess: (_, { id }) => {
      queryClient.invalidateQueries({ queryKey: ['tenants'] });
      queryClient.invalidateQueries({ queryKey: ['tenants', id] });
    },
  });
}

// Call Sessions
export function useActiveSessions(tenantId: string): UseQueryResult<CallSession[], Error> {
  return useQuery({
    queryKey: ['sessions', tenantId, 'active'],
    queryFn: () => api.sessionApi.listActive(tenantId),
    refetchInterval: 5000, // Refresh every 5 seconds for live data
    staleTime: 0,
  });
}

export function useSession(tenantId: string, sessionId: string): UseQueryResult<CallSession, Error> {
  return useQuery({
    queryKey: ['sessions', tenantId, sessionId],
    queryFn: () => api.sessionApi.get(tenantId, sessionId),
    refetchInterval: 2000,
    staleTime: 0,
  });
}

export function useSessions(tenantId: string, params?: { status?: string; limit?: number }): UseQueryResult<CallSession[], Error> {
  return useQuery({
    queryKey: ['sessions', tenantId, params],
    queryFn: () => api.sessionApi.list(tenantId, params),
    staleTime: 2 * 60 * 1000,
  });
}

// Knowledge Base
export function useKnowledge(tenantId: string, params?: { category?: string; intent?: string }): UseQueryResult<KnowledgeEntry[], Error> {
  return useQuery({
    queryKey: ['knowledge', tenantId, params],
    queryFn: () => api.knowledgeApi.list(tenantId, params),
    staleTime: 10 * 60 * 1000,
  });
}

export function useCreateKnowledge(): UseMutationResult<
  KnowledgeEntry,
  Error,
  { tenantId: string; data: Omit<KnowledgeEntry, 'id' | 'createdAt' | 'updatedAt'> }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ tenantId, data }) => api.knowledgeApi.create(tenantId, data),
    onSuccess: (_, { tenantId }) => {
      queryClient.invalidateQueries({ queryKey: ['knowledge', tenantId] });
    },
  });
}

export function useUpdateKnowledge(): UseMutationResult<
  KnowledgeEntry,
  Error,
  { tenantId: string; id: string; data: Partial<KnowledgeEntry> }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ tenantId, id, data }) => api.knowledgeApi.update(tenantId, id, data),
    onSuccess: (_, { tenantId }) => {
      queryClient.invalidateQueries({ queryKey: ['knowledge', tenantId] });
    },
  });
}

export function useBulkImportKnowledge(): UseMutationResult<
  { imported: number },
  Error,
  { tenantId: string; entries: Omit<KnowledgeEntry, 'id' | 'createdAt' | 'updatedAt'>[] }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ tenantId, entries }) => api.knowledgeApi.bulkImport(tenantId, entries),
    onSuccess: (_, { tenantId }) => {
      queryClient.invalidateQueries({ queryKey: ['knowledge', tenantId] });
    },
  });
}

// Providers
export function useProviders(tenantId: string): UseQueryResult<Provider[], Error> {
  return useQuery({
    queryKey: ['providers', tenantId],
    queryFn: () => api.providerApi.list(tenantId),
    staleTime: 10 * 60 * 1000,
  });
}

export function useCreateProvider(): UseMutationResult<
  Provider,
  Error,
  { tenantId: string; data: Omit<Provider, 'id' | 'createdAt'> }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ tenantId, data }) => api.providerApi.create(tenantId, data),
    onSuccess: (_, { tenantId }) => {
      queryClient.invalidateQueries({ queryKey: ['providers', tenantId] });
    },
  });
}

// Voice Personas
export function usePersonas(tenantId: string): UseQueryResult<VoicePersona[], Error> {
  return useQuery({
    queryKey: ['personas', tenantId],
    queryFn: () => api.personaApi.list(tenantId),
    staleTime: 10 * 60 * 1000,
  });
}

export function useCreatePersona(): UseMutationResult<
  VoicePersona,
  Error,
  { tenantId: string; data: Omit<VoicePersona, 'id' | 'createdAt'> }
> {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ tenantId, data }) => api.personaApi.create(tenantId, data),
    onSuccess: (_, { tenantId }) => {
      queryClient.invalidateQueries({ queryKey: ['personas', tenantId] });
    },
  });
}

// Usage
export function useUsageSummary(tenantId: string, date: string): UseQueryResult<UsageDailySummary | null, Error> {
  return useQuery({
    queryKey: ['usage', tenantId, date],
    queryFn: () => api.usageApi.getSummary(tenantId, date),
    staleTime: 5 * 60 * 1000,
  });
}

export function useUsageSummaries(tenantId: string, startDate: string, endDate: string): UseQueryResult<UsageDailySummary[], Error> {
  return useQuery({
    queryKey: ['usage', tenantId, startDate, endDate],
    queryFn: () => api.usageApi.listSummaries(tenantId, startDate, endDate),
    staleTime: 5 * 60 * 1000,
  });
}

// Audit
export function useAudit(tenantId: string, params?: { limit?: number; offset?: number; userId?: string }): UseQueryResult<AuditLogEntry[], Error> {
  return useQuery({
    queryKey: ['audit', tenantId, params],
    queryFn: () => api.auditApi.list(tenantId, params),
    staleTime: 2 * 60 * 1000,
  });
}

// Supervisor Commands
export function useSupervisorListen(): UseMutationResult<void, Error, { tenantId: string; sessionId: string }> {
  return useMutation({
    mutationFn: ({ tenantId, sessionId }) => api.supervisorApi.listen(tenantId, sessionId),
  });
}

export function useSupervisorWhisper(): UseMutationResult<void, Error, { tenantId: string; sessionId: string; text: string }> {
  return useMutation({
    mutationFn: ({ tenantId, sessionId, text }) => api.supervisorApi.whisper(tenantId, sessionId, text),
  });
}

export function useSupervisorTakeover(): UseMutationResult<void, Error, { tenantId: string; sessionId: string; reason: string }> {
  return useMutation({
    mutationFn: ({ tenantId, sessionId, reason }) => api.supervisorApi.takeover(tenantId, sessionId, reason),
  });
}

export function useSupervisorRelease(): UseMutationResult<void, Error, { tenantId: string; sessionId: string }> {
  return useMutation({
    mutationFn: ({ tenantId, sessionId }) => api.supervisorApi.release(tenantId, sessionId),
  });
}
