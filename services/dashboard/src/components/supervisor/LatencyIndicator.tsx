'use client';

import { formatLatency, getLatencyColor } from '@/lib/utils';

interface LatencyIndicatorProps {
  p50: number;
  p95: number;
  current?: number;
  history?: number[];
}

export default function LatencyIndicator({
  p50,
  p95,
  current,
  history = [],
}: LatencyIndicatorProps) {
  const maxValue = Math.max(p95, ...(history || [])) || 1500;
  const scale = 200 / maxValue;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-gray-700">Latency</span>
        {current && <span className={`text-sm font-bold ${getLatencyColor(current)}`}>{formatLatency(current)}</span>}
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-2 gap-2">
        <div className="bg-gray-50 p-3 rounded-lg">
          <p className="text-xs text-gray-600">P50</p>
          <p className="text-lg font-semibold text-gray-900">{formatLatency(p50)}</p>
        </div>
        <div className="bg-gray-50 p-3 rounded-lg">
          <p className="text-xs text-gray-600">P95</p>
          <p className="text-lg font-semibold text-gray-900">{formatLatency(p95)}</p>
        </div>
      </div>

      {/* Sparkline */}
      {history && history.length > 0 && (
        <div className="space-y-2">
          <p className="text-xs text-gray-600">Last 10 measurements</p>
          <svg className="w-full h-12" viewBox={`0 0 ${history.length * 20} 50`} preserveAspectRatio="none">
            {/* Grid lines */}
            <line x1="0" y1="40" x2={history.length * 20} y2="40" stroke="#e5e7eb" strokeWidth="1" />

            {/* Area under curve */}
            <path
              d={`M 0 40 ${history
                .map((value, i) => `L ${i * 20} ${40 - value * scale}`)
                .join(' ')} L ${(history.length - 1) * 20} 40 Z`}
              fill="#3b82f6"
              opacity="0.1"
            />

            {/* Line */}
            <polyline
              points={history
                .map((value, i) => `${i * 20},${40 - value * scale}`)
                .join(' ')}
              fill="none"
              stroke="#3b82f6"
              strokeWidth="2"
              vectorEffect="non-scaling-stroke"
            />

            {/* Points */}
            {history.map((value, i) => (
              <circle
                key={i}
                cx={i * 20}
                cy={40 - value * scale}
                r="2"
                fill="#3b82f6"
              />
            ))}
          </svg>
        </div>
      )}
    </div>
  );
}
