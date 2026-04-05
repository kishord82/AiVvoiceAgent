'use client';

import DashboardLayout from '@/components/layout/DashboardLayout';
import MetricCard from '@/components/analytics/MetricCard';
import CallVolumeChart from '@/components/analytics/CallVolumeChart';
import TierDistributionChart from '@/components/analytics/TierDistributionChart';
import SentimentTrendChart from '@/components/analytics/SentimentTrendChart';
import DataTable from '@/components/common/DataTable';
import { BarChart3, TrendingUp, Zap, Clock } from 'lucide-react';

// Mock data
const callVolumeData = [
  { time: '00:00', calls: 5, contained: 4, escalated: 1 },
  { time: '04:00', calls: 8, contained: 6, escalated: 2 },
  { time: '08:00', calls: 24, contained: 19, escalated: 5 },
  { time: '12:00', calls: 42, contained: 35, escalated: 7 },
  { time: '16:00', calls: 38, contained: 32, escalated: 6 },
  { time: '20:00', calls: 28, contained: 23, escalated: 5 },
  { time: '23:59', calls: 12, contained: 10, escalated: 2 },
];

const sentimentTrendData = [
  { hour: '00:00', sentiment: 0.2 },
  { hour: '04:00', sentiment: 0.15 },
  { hour: '08:00', sentiment: 0.3 },
  { hour: '12:00', sentiment: 0.42 },
  { hour: '16:00', sentiment: 0.38 },
  { hour: '20:00', sentiment: 0.25 },
  { hour: '23:59', sentiment: 0.18 },
];

const topUnansweredQuestions = [
  { id: '1', question: 'How do I reset my password?', count: 127 },
  { id: '2', question: 'What are your business hours?', count: 95 },
  { id: '3', question: 'Can I cancel my subscription?', count: 82 },
  { id: '4', question: 'What payment methods do you accept?', count: 71 },
  { id: '5', question: 'How do I contact support?', count: 65 },
];

export default function AnalyticsDashboard() {
  const columns = [
    { key: 'question', label: 'Question', sortable: true },
    {
      key: 'count',
      label: 'Unanswered Count',
      render: (value: number) => <span className="font-semibold">{value}</span>,
    },
    {
      key: 'id',
      label: 'Action',
      render: () => (
        <button className="text-blue-600 hover:text-blue-700 font-medium text-sm">
          Add to KB
        </button>
      ),
    },
  ];

  return (
    <DashboardLayout title="Analytics Dashboard" tenantName="Demo Tenant">
      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <MetricCard
          title="Total Calls (Today)"
          value="2,847"
          change={{ value: 12, period: 'vs yesterday' }}
          icon={<BarChart3 size={20} />}
          color="blue"
          variant="large"
        />
        <MetricCard
          title="Containment Rate"
          value="87.2%"
          change={{ value: 3, period: 'vs yesterday' }}
          icon={<TrendingUp size={20} />}
          color="green"
          variant="large"
        />
        <MetricCard
          title="Avg Latency"
          value="620ms"
          change={{ value: -5, period: 'vs yesterday' }}
          icon={<Clock size={20} />}
          color="orange"
          variant="large"
        />
        <MetricCard
          title="Cost per Call"
          value="₹1.24"
          change={{ value: -8, period: 'vs yesterday' }}
          icon={<Zap size={20} />}
          color="purple"
          variant="large"
        />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8 mb-8">
        <CallVolumeChart data={callVolumeData} type="line" title="Call Volume (Today)" />
        <TierDistributionChart
          data={{
            tier0: 1200,
            tier1: 850,
            tier2: 620,
            tier3: 140,
            human: 37,
          }}
        />
      </div>

      <div className="mb-8">
        <SentimentTrendChart data={sentimentTrendData} title="Average Sentiment (Today)" />
      </div>

      {/* Tier 0 Hit Rate */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-8">
        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Tier 0 Hit Rate</h3>
          <div className="flex items-end gap-2 mb-4">
            <div className="flex-1">
              <div className="h-20 bg-green-100 rounded flex items-end justify-center border-l-4 border-green-600">
                <span className="text-2xl font-bold text-green-800">42.2%</span>
              </div>
            </div>
            <div className="text-right">
              <p className="text-sm text-gray-600">Configuration cache</p>
              <p className="text-sm text-gray-600">cost savings</p>
              <p className="text-lg font-bold text-green-600 mt-2">₹53K/mo</p>
            </div>
          </div>
          <p className="text-xs text-gray-500">
            Calls resolved purely from config/cache without LLM inference
          </p>
        </div>

        <div className="bg-white rounded-lg border border-gray-200 p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">LLM Cost Breakdown</h3>
          <div className="space-y-3">
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-700">Tier 1 (Mini)</span>
              <span className="text-sm font-semibold">₹8,420 (28%)</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-700">Tier 2 (Sonnet)</span>
              <span className="text-sm font-semibold">₹15,780 (52%)</span>
            </div>
            <div className="flex justify-between items-center">
              <span className="text-sm text-gray-700">Tier 3 (Extended)</span>
              <span className="text-sm font-semibold">₹4,320 (14%)</span>
            </div>
            <div className="flex justify-between items-center pt-3 border-t border-gray-200">
              <span className="text-sm font-bold text-gray-900">Total LLM Cost</span>
              <span className="text-sm font-bold text-gray-900">₹28,520/mo</span>
            </div>
          </div>
        </div>
      </div>

      {/* Top Unanswered Questions */}
      <div className="bg-white rounded-lg border border-gray-200 p-6">
        <h2 className="text-lg font-semibold text-gray-900 mb-4">Top Unanswered Questions</h2>
        <p className="text-sm text-gray-600 mb-4">
          These are the most common questions that weren't answered by the knowledge base
        </p>
        <DataTable columns={columns} data={topUnansweredQuestions} />
      </div>
    </DashboardLayout>
  );
}
