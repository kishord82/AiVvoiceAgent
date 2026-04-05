'use client';

import { useState } from 'react';
import DashboardLayout from '@/components/layout/DashboardLayout';
import LiveCallCard from '@/components/supervisor/LiveCallCard';
import TranscriptPanel from '@/components/supervisor/TranscriptPanel';
import SentimentGauge from '@/components/supervisor/SentimentGauge';
import LatencyIndicator from '@/components/supervisor/LatencyIndicator';
import SupervisorControls from '@/components/supervisor/SupervisorControls';
import MetricCard from '@/components/analytics/MetricCard';
import LoadingSpinner from '@/components/common/LoadingSpinner';
import { useSupervisor } from '@/hooks/useSupervisor';
import { useSupervisorListen, useSupervisorWhisper, useSupervisorTakeover } from '@/hooks/useApi';
import {
  Phone,
  Clock,
  Zap,
  TrendingUp,
  AlertCircle,
} from 'lucide-react';

export default function SupervisorDashboard() {
  const [tenantId] = useState('default-tenant');
  const [supervisorId] = useState('supervisor-001');
  const [supervisorMode, setSupervisorMode] = useState<'listen' | 'whisper' | 'active'>('listen');

  const {
    isConnected,
    activeCalls,
    selectedCall,
    selectCall,
    alerts,
    dismissAlert,
    commands,
  } = useSupervisor({ tenantId, supervisorId });

  const listenMutation = useSupervisorListen();
  const whisperMutation = useSupervisorWhisper();
  const takeoverMutation = useSupervisorTakeover();

  const handleListen = async () => {
    if (selectedCall) {
      setSupervisorMode('listen');
      await listenMutation.mutateAsync({ tenantId, sessionId: selectedCall.id });
    }
  };

  const handleWhisper = async (text: string) => {
    if (selectedCall) {
      setSupervisorMode('whisper');
      await whisperMutation.mutateAsync({ tenantId, sessionId: selectedCall.id, text });
    }
  };

  const handleTakeover = async () => {
    if (selectedCall) {
      setSupervisorMode('active');
      await takeoverMutation.mutateAsync({
        tenantId,
        sessionId: selectedCall.id,
        reason: 'Supervisor intervention',
      });
    }
  };

  const activeCallsCount = activeCalls.length;
  const avgLatency =
    activeCalls.reduce((sum, call) => sum + (call.duration || 0), 0) / Math.max(activeCallsCount, 1);
  const avgSentiment =
    activeCalls.reduce((sum, call) => sum + (call.sentimentAvg || 0), 0) / Math.max(activeCallsCount, 1);
  const containmentRate =
    ((activeCallsCount - (alerts.filter((a) => a.level === 'red').length || 0)) /
      Math.max(activeCallsCount, 1)) *
    100;

  return (
    <DashboardLayout
      title="Supervisor Dashboard"
      tenantName="Demo Tenant"
      activeCallsCount={activeCallsCount}
      alertsCount={alerts.length}
    >
      {!isConnected && (
        <div className="mb-6 p-4 bg-yellow-50 border border-yellow-200 rounded-lg flex items-start gap-3">
          <AlertCircle size={20} className="text-yellow-600 flex-shrink-0 mt-0.5" />
          <div>
            <p className="font-medium text-yellow-900">Connecting...</p>
            <p className="text-sm text-yellow-800">Establishing real-time connection to call network</p>
          </div>
        </div>
      )}

      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
        <MetricCard
          title="Active Calls"
          value={activeCallsCount}
          icon={<Phone size={20} />}
          color="blue"
        />
        <MetricCard
          title="Avg Latency"
          value={`${avgLatency.toFixed(0)}ms`}
          icon={<Clock size={20} />}
          color="green"
        />
        <MetricCard
          title="Avg Sentiment"
          value={(avgSentiment * 100).toFixed(0)}
          icon={<TrendingUp size={20} />}
          color="purple"
        />
        <MetricCard
          title="Containment Rate"
          value={`${containmentRate.toFixed(0)}%`}
          icon={<Zap size={20} />}
          color="orange"
        />
      </div>

      {/* Main content */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
        {/* Live calls list */}
        <div className="lg:col-span-1">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Live Calls</h2>
          {activeCallsCount === 0 ? (
            <div className="bg-white rounded-lg border border-gray-200 p-8 text-center">
              <Phone size={32} className="mx-auto text-gray-300 mb-2" />
              <p className="text-gray-500">No active calls</p>
            </div>
          ) : (
            <div className="space-y-3 max-h-96 overflow-y-auto">
              {activeCalls.map((call) => (
                <LiveCallCard
                  key={call.id}
                  call={call}
                  isSelected={selectedCall?.id === call.id}
                  onClick={() => selectCall(call.id)}
                  onListen={handleListen}
                  onTakeover={handleTakeover}
                />
              ))}
            </div>
          )}
        </div>

        {/* Selected call details */}
        <div className="lg:col-span-2 space-y-6">
          {selectedCall ? (
            <>
              {/* Transcript */}
              <div>
                <h2 className="text-lg font-semibold text-gray-900 mb-4">Call Transcript</h2>
                <TranscriptPanel
                  turns={selectedCall.transcriptTurns}
                  isLoading={false}
                />
              </div>

              {/* Metrics & Controls */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
                {/* Sentiment */}
                <div className="bg-white rounded-lg border border-gray-200 p-4">
                  <SentimentGauge
                    score={selectedCall.sentimentAvg || 0}
                    trend={selectedCall.sentimentTrend}
                    showLabel={true}
                  />
                </div>

                {/* Latency */}
                <div className="bg-white rounded-lg border border-gray-200 p-4">
                  <LatencyIndicator
                    p50={selectedCall.duration ? selectedCall.duration / 2 : 400}
                    p95={selectedCall.duration ? selectedCall.duration / 1.2 : 900}
                    current={selectedCall.duration ? selectedCall.duration / 1.5 : 600}
                    history={[300, 350, 380, 400, 420, 450, 480, 500, 550, 600]}
                  />
                </div>

                {/* Controls */}
                <div className="bg-white rounded-lg border border-gray-200 p-4">
                  <SupervisorControls
                    mode={supervisorMode}
                    isLoading={
                      listenMutation.isPending ||
                      whisperMutation.isPending ||
                      takeoverMutation.isPending
                    }
                    onListen={handleListen}
                    onWhisper={handleWhisper}
                    onTakeover={handleTakeover}
                  />
                </div>
              </div>
            </>
          ) : (
            <div className="bg-white rounded-lg border border-gray-200 p-12 text-center">
              <p className="text-gray-500">Select a call to view details</p>
            </div>
          )}
        </div>
      </div>

      {/* Alerts sidebar */}
      {alerts.length > 0 && (
        <div className="fixed bottom-4 right-4 w-96 max-h-96 overflow-y-auto space-y-2">
          {alerts.map((alert) => (
            <div
              key={alert.id}
              className={`p-4 rounded-lg border backdrop-blur-sm cursor-pointer transition-all ${
                alert.level === 'critical'
                  ? 'bg-red-50 border-red-200'
                  : alert.level === 'red'
                  ? 'bg-red-50 border-red-200'
                  : alert.level === 'yellow'
                  ? 'bg-yellow-50 border-yellow-200'
                  : 'bg-blue-50 border-blue-200'
              }`}
              onClick={() => dismissAlert(alert.id)}
            >
              <p className="text-sm font-medium text-gray-900">{alert.message}</p>
              <p className="text-xs text-gray-600 mt-1">Click to dismiss</p>
            </div>
          ))}
        </div>
      )}
    </DashboardLayout>
  );
}
