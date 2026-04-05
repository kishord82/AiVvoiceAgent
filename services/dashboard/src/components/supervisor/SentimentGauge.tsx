'use client';

import { formatSentiment } from '@/lib/utils';
import { TrendingUp, TrendingDown } from 'lucide-react';

interface SentimentGaugeProps {
  score: number;
  trend?: 'improving' | 'declining' | 'stable';
  showLabel?: boolean;
}

export default function SentimentGauge({ score, trend, showLabel = true }: SentimentGaugeProps) {
  const { label, color } = formatSentiment(score);
  const percentage = ((score + 1) / 2) * 100;

  return (
    <div className="space-y-3">
      <div className="flex items-center justify-between">
        <span className="text-sm font-medium text-gray-700">Sentiment</span>
        {trend && (
          <div className="flex items-center gap-1">
            {trend === 'improving' && (
              <TrendingUp size={16} className="text-green-600" />
            )}
            {trend === 'declining' && (
              <TrendingDown size={16} className="text-red-600" />
            )}
            <span className="text-xs text-gray-500">{trend}</span>
          </div>
        )}
      </div>

      {/* Circular gauge */}
      <div className="flex items-center justify-center">
        <div className="relative w-32 h-32">
          <svg className="w-full h-full" viewBox="0 0 100 100">
            {/* Background circle */}
            <circle cx="50" cy="50" r="45" fill="none" stroke="#f0f0f0" strokeWidth="8" />

            {/* Score arc */}
            <circle
              cx="50"
              cy="50"
              r="45"
              fill="none"
              stroke={color === 'text-green-600' ? '#16a34a' : color === 'text-yellow-600' ? '#eab308' : '#dc2626'}
              strokeWidth="8"
              strokeDasharray={`${(percentage / 100) * 283} 283`}
              strokeLinecap="round"
              transform="rotate(-90 50 50)"
            />
          </svg>

          {/* Center label */}
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className={`text-2xl font-bold ${color}`}>{(score * 100).toFixed(0)}</span>
            {showLabel && <span className="text-xs text-gray-500">{label}</span>}
          </div>
        </div>
      </div>

      {/* Scale */}
      <div className="flex justify-between text-xs text-gray-500 px-2">
        <span>Negative</span>
        <span>Neutral</span>
        <span>Positive</span>
      </div>
    </div>
  );
}
