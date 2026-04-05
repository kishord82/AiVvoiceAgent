'use client';

import DashboardLayout from '@/components/layout/DashboardLayout';
import MetricCard from '@/components/analytics/MetricCard';
import { Users, Database, Mic, RefreshCw } from 'lucide-react';
import Link from 'next/link';

export default function AdminDashboard() {
  return (
    <DashboardLayout title="Admin Portal" tenantName="Demo Tenant">
      {/* Quick Stats */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
        <MetricCard
          title="Total Tenants"
          value="12"
          change={{ value: 2, period: 'this month' }}
          icon={<Users size={20} />}
          color="blue"
        />
        <MetricCard
          title="Knowledge Entries"
          value="2,430"
          change={{ value: 18, period: 'this month' }}
          icon={<Database size={20} />}
          color="green"
        />
        <MetricCard
          title="Voice Personas"
          value="8"
          change={{ value: 1, period: 'this month' }}
          icon={<Mic size={20} />}
          color="purple"
        />
        <MetricCard
          title="Active Providers"
          value="156"
          change={{ value: 5, period: 'this month' }}
          icon={<RefreshCw size={20} />}
          color="orange"
        />
      </div>

      {/* Admin Sections */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        {/* Tenant Management */}
        <Link href="/admin/tenants">
          <div className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 bg-blue-100 rounded-lg flex items-center justify-center">
                <Users size={24} className="text-blue-600" />
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-gray-900">Tenant Management</h3>
                <p className="text-gray-600 text-sm mt-1">
                  Create, edit, and manage tenant configurations, subscriptions, and compliance settings.
                </p>
                <div className="mt-4 flex items-center gap-2 text-sm text-blue-600 font-medium">
                  Manage Tenants
                  <span>→</span>
                </div>
              </div>
            </div>
          </div>
        </Link>

        {/* Knowledge Base */}
        <Link href="/admin/knowledge">
          <div className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 bg-green-100 rounded-lg flex items-center justify-center">
                <Database size={24} className="text-green-600" />
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-gray-900">Knowledge Base</h3>
                <p className="text-gray-600 text-sm mt-1">
                  Manage Q&A, FAQs, and domain knowledge. Bulk import and categorize entries by intent.
                </p>
                <div className="mt-4 flex items-center gap-2 text-sm text-green-600 font-medium">
                  Manage Knowledge
                  <span>→</span>
                </div>
              </div>
            </div>
          </div>
        </Link>

        {/* Providers */}
        <Link href="/admin/providers">
          <div className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 bg-orange-100 rounded-lg flex items-center justify-center">
                <RefreshCw size={24} className="text-orange-600" />
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-gray-900">Provider Management</h3>
                <p className="text-gray-600 text-sm mt-1">
                  Configure call routing, schedules, phonetic aliases, and provider departments.
                </p>
                <div className="mt-4 flex items-center gap-2 text-sm text-orange-600 font-medium">
                  Manage Providers
                  <span>→</span>
                </div>
              </div>
            </div>
          </div>
        </Link>

        {/* Voice Personas */}
        <Link href="/admin/personas">
          <div className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-md transition-shadow cursor-pointer">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 bg-purple-100 rounded-lg flex items-center justify-center">
                <Mic size={24} className="text-purple-600" />
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-gray-900">Voice Personas</h3>
                <p className="text-gray-600 text-sm mt-1">
                  Create and customize voice personalities with TTS, language, and greeting settings.
                </p>
                <div className="mt-4 flex items-center gap-2 text-sm text-purple-600 font-medium">
                  Manage Personas
                  <span>→</span>
                </div>
              </div>
            </div>
          </div>
        </Link>

        {/* Onboarding Wizard */}
        <Link href="/admin/onboarding">
          <div className="bg-white rounded-lg border border-gray-200 p-6 hover:shadow-md transition-shadow cursor-pointer md:col-span-2">
            <div className="flex items-start gap-4">
              <div className="w-12 h-12 bg-red-100 rounded-lg flex items-center justify-center">
                <RefreshCw size={24} className="text-red-600" />
              </div>
              <div className="flex-1">
                <h3 className="text-lg font-semibold text-gray-900">CSV Onboarding Wizard</h3>
                <p className="text-gray-600 text-sm mt-1">
                  Bulk import providers, departments, and knowledge base entries. Configure voice personas and run test scenarios before go-live.
                </p>
                <div className="mt-4 flex items-center gap-2 text-sm text-red-600 font-medium">
                  Start Onboarding
                  <span>→</span>
                </div>
              </div>
            </div>
          </div>
        </Link>
      </div>
    </DashboardLayout>
  );
}
