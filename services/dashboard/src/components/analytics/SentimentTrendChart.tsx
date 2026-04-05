'use client';

import {
  AreaChart,
  Area,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from 'recharts';

interface SentimentDataPoint {
  hour?: string;
  date?: string;
  sentiment?: number;
  [key: string]: unknown;
}

interface SentimentTrendChartProps {
  data: SentimentDataPoint[];
  title?: string;
}

export default function SentimentTrendChart({
  data,
  title = 'Sentiment Trend',
}: SentimentTrendChartProps) {
  if (!data || data.length === 0) {
    return (
      <div className="w-full h-64 bg-white rounded-lg border border-gray-200 flex items-center justify-center">
        <p className="text-gray-500">No sentiment data available</p>
      </div>
    );
  }

  const avgSentiment =
    data.reduce((sum, point) => sum + (point.sentiment || 0), 0) / data.length;

  return (
    <div className="w-full bg-white rounded-lg border border-gray-200 p-6">
      <div className="flex items-start justify-between mb-4">
        <div>
          <h3 className="text-lg font-semibold text-gray-900">{title}</h3>
          <p className="text-sm text-gray-500 mt-1">
            Average sentiment: <span className="font-semibold text-gray-900">{avgSentiment.toFixed(2)}</span>
          </p>
        </div>
      </div>

      <ResponsiveContainer width="100%" height={300}>
        <AreaChart data={data}>
          <defs>
            <linearGradient id="colorSentiment" x1="0" y1="0" x2="0" y2="1">
              <stop offset="5%" stopColor="#3b82f6" stopOpacity={0.8} />
              <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.1} />
            </linearGradient>
          </defs>
          <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
          <XAxis
            dataKey="hour"
            stroke="#9ca3af"
            style={{ fontSize: '12px' }}
          />
          <YAxis
            stroke="#9ca3af"
            style={{ fontSize: '12px' }}
            domain={[-1, 1]}
          />
          <Tooltip
            contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb' }}
            formatter={(value: number) => [value.toFixed(2), 'Sentiment']}
          />
          <ReferenceLine
            y={0}
            stroke="#9ca3af"
            strokeDasharray="3 3"
            label="Neutral"
          />
          <Area
            type="monotone"
            dataKey="sentiment"
            stroke="#3b82f6"
            fillOpacity={1}
            fill="url(#colorSentiment)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
