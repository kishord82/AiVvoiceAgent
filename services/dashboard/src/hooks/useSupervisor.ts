'use client';

import { useCallback, useEffect } from 'react';
import { useSupervisorStore } from '@/stores/supervisorStore';
import { useWebSocket } from './useWebSocket';
import type { WebSocketMessage, CallSession, Alert } from '@/types';

interface UseSupervisorOptions {
  tenantId: string;
  supervisorId: string;
  enabled?: boolean;
}

export function useSupervisor({ tenantId, supervisorId, enabled = true }: UseSupervisorOptions) {
  const store = useSupervisorStore();

  const handleWebSocketMessage = useCallback(
    (message: WebSocketMessage) => {
      switch (message.type) {
        case 'session.started':
          store.addCall(message.payload);
          break;

        case 'session.updated':
          const currentCall = store.activeCalls.get(message.payload.id!);
          if (currentCall) {
            store.updateCall(message.payload.id!, {
              ...currentCall,
              ...message.payload,
            });
          }
          break;

        case 'session.ended':
          store.removeCall(message.payload.sessionId);
          break;

        case 'turn.added':
          const turnSessionId = message.payload.sessionId;
          const turnCall = store.activeCalls.get(turnSessionId);
          if (turnCall) {
            store.updateCall(turnSessionId, {
              ...turnCall,
              transcriptTurns: [...turnCall.transcriptTurns, message.payload],
            });
          }
          break;

        case 'sentiment.updated':
          const sentimentCall = store.activeCalls.get(message.payload.sessionId);
          if (sentimentCall) {
            store.updateCall(message.payload.sessionId, {
              ...sentimentCall,
              sentimentAvg: message.payload.sentiment.score,
              sentimentTrend: message.payload.sentiment.trend,
            });
          }
          break;

        case 'latency.updated':
          // Latency updates are handled by the live call card component via WebSocket
          break;

        case 'alert.new':
          store.addAlert(message.payload);
          break;

        case 'alert.dismissed':
          store.dismissAlert(message.payload.alertId);
          break;

        case 'error':
          console.error('WebSocket error:', message.payload.message);
          break;
      }
    },
    [store]
  );

  const { isConnected, send } = useWebSocket({
    url: `/ws/supervisor/${tenantId}/${supervisorId}`,
    onMessage: handleWebSocketMessage,
    onConnect: () => {
      console.log('Supervisor WebSocket connected');
    },
    onDisconnect: () => {
      console.log('Supervisor WebSocket disconnected');
    },
  });

  const whisper = useCallback(
    (callId: string, text: string) => {
      send({
        type: 'supervisor.action',
        payload: {
          action: 'whisper',
          callId,
          supervisorId,
          payload: { whisperText: text },
          timestamp: new Date().toISOString(),
        },
      });
    },
    [send, supervisorId]
  );

  const pause = useCallback(
    (callId: string) => {
      send({
        type: 'supervisor.action',
        payload: {
          action: 'pause',
          callId,
          supervisorId,
          timestamp: new Date().toISOString(),
        },
      });
    },
    [send, supervisorId]
  );

  const takeover = useCallback(
    (callId: string, reason: string) => {
      send({
        type: 'supervisor.action',
        payload: {
          action: 'takeover',
          callId,
          supervisorId,
          payload: { reason },
          timestamp: new Date().toISOString(),
        },
      });
    },
    [send, supervisorId]
  );

  const release = useCallback(
    (callId: string) => {
      send({
        type: 'supervisor.action',
        payload: {
          action: 'release',
          callId,
          supervisorId,
          timestamp: new Date().toISOString(),
        },
      });
    },
    [send, supervisorId]
  );

  const dismissAlert = useCallback(
    (alertId: string) => {
      store.dismissAlert(alertId);
    },
    [store]
  );

  return {
    isConnected,
    activeCalls: Array.from(store.activeCalls.values()),
    selectedCall: store.selectedCallId ? store.activeCalls.get(store.selectedCallId) : null,
    selectCall: store.selectCall,
    alerts: store.alerts,
    dismissAlert,
    commands: {
      whisper,
      pause,
      takeover,
      release,
    },
  };
}
