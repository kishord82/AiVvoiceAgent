'use client';

import DashboardLayout from '@/components/layout/DashboardLayout';
import { useState } from 'react';
import { Copy, RefreshCw, Eye, EyeOff } from 'lucide-react';

export default function SettingsPage() {
  const [showApiKey, setShowApiKey] = useState(false);
  const [copiedKey, setCopiedKey] = useState<string | null>(null);

  const handleCopyKey = (key: string) => {
    navigator.clipboard.writeText(key);
    setCopiedKey(key);
    setTimeout(() => setCopiedKey(null), 2000);
  };

  const apiKeys = [
    { id: 'key_1', name: 'Production API Key', key: 'sk_live_4g8d8g8dg8d8g8d8', createdAt: '2024-01-15', lastUsed: '2 hours ago' },
    { id: 'key_2', name: 'Staging API Key', key: 'sk_test_3f7d7f7d7f7d7f7d', createdAt: '2024-01-10', lastUsed: '1 day ago' },
  ];

  return (
    <DashboardLayout title="Settings" tenantName="Demo Tenant">
      <div className="space-y-8 max-w-4xl">
        {/* System Health */}
        <section className="bg-white rounded-lg border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">System Health</h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {[
              { name: 'Voice Pipeline', status: 'Healthy', uptime: '99.98%' },
              { name: 'Control Plane API', status: 'Healthy', uptime: '99.99%' },
              { name: 'Database', status: 'Healthy', uptime: '99.97%' },
            ].map((service) => (
              <div key={service.name} className="p-4 border border-gray-200 rounded-lg">
                <div className="flex items-center gap-2 mb-2">
                  <div className="w-3 h-3 bg-green-600 rounded-full" />
                  <p className="font-medium text-gray-900">{service.name}</p>
                </div>
                <p className="text-sm text-gray-600">{service.status}</p>
                <p className="text-xs text-gray-500 mt-1">Uptime: {service.uptime}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Feature Flags */}
        <section className="bg-white rounded-lg border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Feature Flags</h2>
          <div className="space-y-3">
            {[
              { name: 'Advanced Analytics', enabled: true, rollout: 100 },
              { name: 'Multi-language Support', enabled: true, rollout: 100 },
              { name: 'Sentiment Analysis V2', enabled: false, rollout: 0 },
              { name: 'Real-time Collaboration', enabled: false, rollout: 25 },
            ].map((flag) => (
              <div key={flag.name} className="flex items-center justify-between p-3 hover:bg-gray-50 rounded-lg transition-colors">
                <div className="flex-1">
                  <p className="font-medium text-gray-900">{flag.name}</p>
                  <p className="text-xs text-gray-500">{flag.rollout}% rollout</p>
                </div>
                <div className="flex items-center gap-3">
                  <button
                    className={`relative inline-flex w-11 h-6 rounded-full transition-colors ${
                      flag.enabled ? 'bg-blue-600' : 'bg-gray-300'
                    }`}
                  >
                    <span
                      className={`inline-block w-5 h-5 transform bg-white rounded-full transition-transform ${
                        flag.enabled ? 'translate-x-5' : 'translate-x-0.5'
                      }`}
                    />
                  </button>
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* API Keys Management */}
        <section className="bg-white rounded-lg border border-gray-200 p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-lg font-semibold text-gray-900">API Keys</h2>
            <button className="px-3 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors">
              Generate New Key
            </button>
          </div>

          <div className="space-y-4">
            {apiKeys.map((apiKey) => (
              <div key={apiKey.id} className="p-4 border border-gray-200 rounded-lg space-y-3">
                <div className="flex items-start justify-between">
                  <div>
                    <p className="font-medium text-gray-900">{apiKey.name}</p>
                    <p className="text-xs text-gray-500 mt-1">Created {apiKey.createdAt}</p>
                  </div>
                  <button className="p-1 hover:bg-gray-100 rounded transition-colors">
                    <RefreshCw size={16} className="text-gray-600" />
                  </button>
                </div>

                <div className="flex items-center gap-2">
                  <div className="flex-1 px-3 py-2 bg-gray-50 rounded border border-gray-200 font-mono text-sm">
                    {showApiKey ? apiKey.key : '•'.repeat(apiKey.key.length)}
                  </div>
                  <button
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="p-2 hover:bg-gray-100 rounded transition-colors"
                  >
                    {showApiKey ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                  <button
                    onClick={() => handleCopyKey(apiKey.key)}
                    className="p-2 hover:bg-gray-100 rounded transition-colors"
                  >
                    <Copy size={16} className={copiedKey === apiKey.key ? 'text-green-600' : 'text-gray-600'} />
                  </button>
                </div>

                <p className="text-xs text-gray-600">Last used: {apiKey.lastUsed}</p>
              </div>
            ))}
          </div>
        </section>

        {/* Audit Log */}
        <section className="bg-white rounded-lg border border-gray-200 p-6">
          <h2 className="text-lg font-semibold text-gray-900 mb-4">Recent Audit Logs</h2>
          <div className="space-y-3">
            {[
              { action: 'Created new tenant', user: 'admin@vaya.io', timestamp: '2 hours ago' },
              { action: 'Updated knowledge base', user: 'kbase-manager@vaya.io', timestamp: '4 hours ago' },
              { action: 'Generated API key', user: 'dev@vaya.io', timestamp: '1 day ago' },
              { action: 'Modified voice persona', user: 'voice-team@vaya.io', timestamp: '2 days ago' },
            ].map((log, idx) => (
              <div key={idx} className="flex items-center justify-between p-3 hover:bg-gray-50 rounded-lg transition-colors border-b border-gray-100 last:border-b-0">
                <div>
                  <p className="font-medium text-gray-900 text-sm">{log.action}</p>
                  <p className="text-xs text-gray-500 mt-1">{log.user}</p>
                </div>
                <p className="text-xs text-gray-500">{log.timestamp}</p>
              </div>
            ))}
          </div>
          <button className="mt-4 w-full px-4 py-2 border border-gray-300 rounded-lg text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors">
            View All Logs
          </button>
        </section>
      </div>
    </DashboardLayout>
  );
}
