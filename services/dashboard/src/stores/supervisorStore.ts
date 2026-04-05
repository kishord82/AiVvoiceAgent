'use client';

import { create } from 'zustand';
import type { CallSession, Alert } from '@/types';

interface SupervisorStoreState {
  activeCalls: Map<string, CallSession>;
  selectedCallId: string | null;
  alerts: Alert[];
  supervisorMode: 'listen' | 'whisper' | 'active';

  addCall: (call: CallSession) => void;
  updateCall: (callId: string, call: Partial<CallSession>) => void;
  removeCall: (callId: string) => void;
  selectCall: (callId: string | null) => void;

  addAlert: (alert: Alert) => void;
  dismissAlert: (alertId: string) => void;
  clearAlerts: () => void;

  setSupervisorMode: (mode: 'listen' | 'whisper' | 'active') => void;
  clearAll: () => void;
}

export const useSupervisorStore = create<SupervisorStoreState>((set) => ({
  activeCalls: new Map(),
  selectedCallId: null,
  alerts: [],
  supervisorMode: 'listen',

  addCall: (call: CallSession) =>
    set((state) => {
      const newCalls = new Map(state.activeCalls);
      newCalls.set(call.id, call);
      return { activeCalls: newCalls };
    }),

  updateCall: (callId: string, call: Partial<CallSession>) =>
    set((state) => {
      const newCalls = new Map(state.activeCalls);
      const existing = newCalls.get(callId);
      if (existing) {
        newCalls.set(callId, { ...existing, ...call });
      }
      return { activeCalls: newCalls };
    }),

  removeCall: (callId: string) =>
    set((state) => {
      const newCalls = new Map(state.activeCalls);
      newCalls.delete(callId);

      // Clear selection if this was the selected call
      const selectedCallId = state.selectedCallId === callId ? null : state.selectedCallId;

      return { activeCalls: newCalls, selectedCallId };
    }),

  selectCall: (callId: string | null) => set({ selectedCallId: callId }),

  addAlert: (alert: Alert) =>
    set((state) => ({
      alerts: [alert, ...state.alerts].slice(0, 50), // Keep last 50 alerts
    })),

  dismissAlert: (alertId: string) =>
    set((state) => ({
      alerts: state.alerts.filter((alert) => alert.id !== alertId),
    })),

  clearAlerts: () => set({ alerts: [] }),

  setSupervisorMode: (mode: 'listen' | 'whisper' | 'active') => set({ supervisorMode: mode }),

  clearAll: () =>
    set({
      activeCalls: new Map(),
      selectedCallId: null,
      alerts: [],
      supervisorMode: 'listen',
    }),
}));
