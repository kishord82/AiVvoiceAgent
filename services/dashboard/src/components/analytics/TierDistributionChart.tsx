'use client';

import { PieChart, Pie, Cell, Legend, Tooltip, ResponsiveContainer } from 'recharts';

interface TierDistributionChartProps {
  data?: {
    tier0?: number;
    tier1?: number;
    tier2?: number;
    tier3?: number;
    human?: number;
  };
}

const TIER_COLORS = {
  tier0: '#10b981',
  tier1: '#3b82f6',
  tier2: '#f59e0b',
  tier3: '#ef4444',
  human: '#a855f7',
};

const TIER_LABELS = {
  tier0: 'Cache',
  tier1: 'Mini',
  tier2: 'Sonnet',
  tier3: 'Extended',
  human: 'Human',
};

export default function TierDistributionChart({ data }: TierDistributionChartProps) {
  const chartData = [
    { name: TIER_LABELS.tier0, value: data?.tier0 || 0, fill: TIER_COLORS.tier0 },
    { name: TIER_LABELS.tier1, value: data?.tier1 || 0, fill: TIER_COLORS.tier1 },
    { name: TIER_LABELS.tier2, value: data?.tier2 || 0, fill: TIER_COLORS.tier2 },
    { name: TIER_LABELS.tier3, value: data?.tier3 || 0, fill: TIER_COLORS.tier3 },
    { name: TIER_LABELS.human, value: data?.human || 0, fill: TIER_COLORS.human },
  ].filter((item) => item.value > 0);

  if (chartData.length === 0) {
    return (
      <div className="w-full h-64 bg-white rounded-lg border border-gray-200 flex items-center justify-center">
        <p className="text-gray-500">No distribution data</p>
      </div>
    );
  }

  const total = chartData.reduce((sum, item) => sum + item.value, 0);

  return (
    <div className="w-full bg-white rounded-lg border border-gray-200 p-6">
      <h3 className="text-lg font-semibold text-gray-900 mb-4">LLM Tier Distribution</h3>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
        <ResponsiveContainer width="100%" height={250}>
          <PieChart>
            <Pie
              data={chartData}
              cx="50%"
              cy="50%"
              innerRadius={60}
              outerRadius={80}
              dataKey="value"
              label={({ name, value }) => `${name}: ${((value / total) * 100).toFixed(1)}%`}
            >
              {chartData.map((entry, index) => (
                <Cell key={`cell-${index}`} fill={entry.fill} />
              ))}
            </Pie>
            <Tooltip formatter={(value: number) => `${((value / total) * 100).toFixed(1)}%`} />
          </PieChart>
        </ResponsiveContainer>

        {/* Stats */}
        <div className="space-y-3">
          {chartData.map((item) => (
            <div key={item.name} className="flex items-center justify-between p-3 bg-gray-50 rounded-lg">
              <div className="flex items-center gap-2">
                <div
                  className="w-3 h-3 rounded-full"
                  style={{ backgroundColor: item.fill }}
                />
                <span className="text-sm font-medium text-gray-700">{item.name}</span>
              </div>
              <div className="text-right">
                <p className="text-sm font-semibold text-gray-900">{item.value}</p>
                <p className="text-xs text-gray-500">
                  {((item.value / total) * 100).toFixed(1)}%
                </p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
