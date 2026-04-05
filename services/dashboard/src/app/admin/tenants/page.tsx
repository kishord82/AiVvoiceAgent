'use client';

import { useState } from 'react';
import DashboardLayout from '@/components/layout/DashboardLayout';
import DataTable from '@/components/common/DataTable';
import { useTenants, useCreateTenant } from '@/hooks/useApi';
import { Plus, Edit2, Trash2 } from 'lucide-react';
import LoadingSpinner from '@/components/common/LoadingSpinner';

export default function TenantsPage() {
  const { data: tenants = [], isLoading } = useTenants();
  const createMutation = useCreateTenant();
  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    verticals: [] as string[],
    region: 'IN' as const,
    subscriptionTier: 'growth' as const,
    complianceMode: 'standard' as const,
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await createMutation.mutateAsync({
        ...formData,
        verticals: formData.verticals as any,
      });
      setShowForm(false);
      setFormData({
        name: '',
        verticals: [],
        region: 'IN',
        subscriptionTier: 'growth',
        complianceMode: 'standard',
      });
    } catch (error) {
      console.error('Failed to create tenant:', error);
    }
  };

  const columns = [
    {
      key: 'name',
      label: 'Tenant Name',
      sortable: true,
    },
    {
      key: 'subscriptionTier',
      label: 'Subscription',
      render: (value: string) => (
        <span className="inline-block px-2.5 py-1 rounded-full text-xs font-medium bg-blue-100 text-blue-800 capitalize">
          {value}
        </span>
      ),
    },
    {
      key: 'region',
      label: 'Region',
      render: (value: string) => <span className="font-medium">{value}</span>,
    },
    {
      key: 'complianceMode',
      label: 'Compliance',
      render: (value: string) => <span className="capitalize text-sm">{value}</span>,
    },
    {
      key: 'id',
      label: 'Actions',
      render: (value: string) => (
        <div className="flex gap-2">
          <button className="p-1 hover:bg-gray-100 rounded transition-colors">
            <Edit2 size={16} className="text-gray-600" />
          </button>
          <button className="p-1 hover:bg-red-100 rounded transition-colors">
            <Trash2 size={16} className="text-red-600" />
          </button>
        </div>
      ),
    },
  ];

  return (
    <DashboardLayout title="Tenant Management" tenantName="Admin">
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-gray-900">Manage Tenants</h2>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors"
        >
          <Plus size={20} />
          New Tenant
        </button>
      </div>

      {showForm && (
        <div className="bg-white rounded-lg border border-gray-200 p-6 mb-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Create New Tenant</h3>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">
                Tenant Name
              </label>
              <input
                type="text"
                value={formData.name}
                onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                required
              />
            </div>

            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Region</label>
                <select
                  value={formData.region}
                  onChange={(e) => setFormData({ ...formData, region: e.target.value as any })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                >
                  <option value="IN">India</option>
                  <option value="US">USA</option>
                  <option value="EU">Europe</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Subscription
                </label>
                <select
                  value={formData.subscriptionTier}
                  onChange={(e) =>
                    setFormData({ ...formData, subscriptionTier: e.target.value as any })
                  }
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                >
                  <option value="starter">Starter</option>
                  <option value="growth">Growth</option>
                  <option value="enterprise">Enterprise</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Compliance</label>
                <select
                  value={formData.complianceMode}
                  onChange={(e) =>
                    setFormData({ ...formData, complianceMode: e.target.value as any })
                  }
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 focus:border-transparent"
                >
                  <option value="standard">Standard</option>
                  <option value="dpdp">DPDP</option>
                  <option value="hipaa">HIPAA</option>
                </select>
              </div>
            </div>

            <div className="flex gap-2 pt-4 border-t border-gray-200">
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
              >
                Create Tenant
              </button>
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg font-medium hover:bg-gray-50 transition-colors"
              >
                Cancel
              </button>
            </div>
          </form>
        </div>
      )}

      {isLoading ? (
        <div className="flex justify-center py-12">
          <LoadingSpinner />
        </div>
      ) : (
        <DataTable
          columns={columns}
          data={tenants.map((t) => ({ ...t, id: t.id }))}
          sortBy="name"
        />
      )}
    </DashboardLayout>
  );
}
