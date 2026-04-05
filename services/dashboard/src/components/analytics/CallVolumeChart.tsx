'use client';

import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts';

interface ChartDataPoint {
  time?: string;
  date?: string;
  calls?: number;
  contained?: number;
  escalated?: number;
  [key: string]: unknown;
}

interface CallVolumeChartProps {
  data: ChartDataPoint[];
  type?: 'line' | 'bar';
  title?: string;
}

export default function CallVolumeChart({
  data,
  type = 'line',
  title = 'Call Volume',
}: CallVolumeChartProps) {
  if (!data || data.length === 0) {
    return (
      <div className="w-full h-64 bg-white rounded-lg border border-gray-200 flex items-center justify-center">
        <p className="text-gray-500">No data available</p>
      </div>
    );
  }

  return (
    <div className="w-full bg-white rounded-lg border border-gray-200 p-6">
      {title && <h3 className="text-lg font-semibold text-gray-900 mb-4">{title}</h3>}
      <ResponsiveContainer width="100%" height={300}>
        {type === 'line' ? (
          <LineChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis dataKey="time" stroke="#9ca3af" style={{ fontSize: '12px' }} />
            <YAxis stroke="#9ca3af" style={{ fontSize: '12px' }} />
            <Tooltip contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb' }} />
            <Legend />
            {data[0]?.calls !== undefined && (
              <Line
                type="monotone"
                dataKey="calls"
                stroke="#3b82f6"
                strokeWidth={2}
                dot={{ fill: '#3b82f6', r: 4 }}
                activeDot={{ r: 6 }}
              />
            )}
            {data[0]?.contained !== undefined && (
              <Line
                type="monotone"
                dataKey="contained"
                stroke="#10b981"
                strokeWidth={2}
                dot={{ fill: '#10b981', r: 4 }}
              />
            )}
          </LineChart>
        ) : (
          <BarChart data={data}>
            <CartesianGrid strokeDasharray="3 3" stroke="#e5e7eb" />
            <XAxis dataKey="date" stroke="#9ca3af" style={{ fontSize: '12px' }} />
            <YAxis stroke="#9ca3af" style={{ fontSize: '12px' }} />
            <Tooltip contentStyle={{ backgroundColor: '#fff', border: '1px solid #e5e7eb' }} />
            <Legend />
            {data[0]?.contained !== undefined && (
              <Bar dataKey="contained" fill="#10b981" name="Contained" />
            )}
            {data[0]?.escalated !== undefined && (
              <Bar dataKey="escalated" fill="#ef4444" name="Escalated" />
            )}
          </BarChart>
        )}
      </ResponsiveContainer>
    </div>
  );
}
