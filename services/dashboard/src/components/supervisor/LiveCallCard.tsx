'use client';

import { formatDuration, formatPhoneNumber, getTierColor, getTierLabel } from '@/lib/utils';
import { Phone, Clock, Zap } from 'lucide-react';
import StatusBadge from '../common/StatusBadge';
import type { CallSession } from '@/types';

interface LiveCallCardProps {
  call: CallSession;
  isSelected?: boolean;
  onClick?: () => void;
  onListen?: () => void;
  onTakeover?: () => void;
}

export default function LiveCallCard({
  call,
  isSelected = false,
  onClick,
  onListen,
  onTakeover,
}: LiveCallCardProps) {
  const duration = call.duration || Math.floor((Date.now() - new Date(call.startTime).getTime()) / 1000);
  const formattedDuration = formatDuration(duration);
  const formattedPhone = formatPhoneNumber(call.callerId);

  return (
    <div
      onClick={onClick}
      className={`p-4 rounded-lg border-2 transition-all cursor-pointer ${
        isSelected
          ? 'bg-blue-50 border-blue-500 shadow-md'
          : 'bg-white border-gray-200 hover:border-gray-300'
      }`}
    >
      {/* Header */}
      <div className="flex items-start justify-between mb-3">
        <div className="flex items-center gap-3">
          <Phone size={20} className="text-gray-400" />
          <div>
            <p className="font-semibold text-gray-900">{formattedPhone}</p>
            <p className="text-xs text-gray-500">{call.departmentId || 'General Queue'}</p>
          </div>
        </div>
        <StatusBadge status={call.status} />
      </div>

      {/* Key metrics */}
      <div className="grid grid-cols-2 gap-3 mb-3">
        <div className="flex items-center gap-2 text-sm">
          <Clock size={16} className="text-gray-400" />
          <span className="text-gray-700 font-medium">{formattedDuration}</span>
        </div>
        <div className={`px-2.5 py-1 rounded text-xs font-bold ${getTierColor(call.llmTier)}`}>
          {getTierLabel(call.llmTier)}
        </div>
      </div>

      {/* Intent & Sentiment */}
      {call.currentIntent && (
        <div className="bg-gray-50 p-2 rounded mb-3">
          <p className="text-xs text-gray-600">Intent</p>
          <div className="flex items-center justify-between">
            <p className="text-sm font-medium text-gray-900">{call.currentIntent.label}</p>
            <span className="text-xs text-gray-500">{(call.currentIntent.confidence * 100).toFixed(0)}%</span>
          </div>
        </div>
      )}

      {/* Sentiment */}
      {call.sentimentAvg !== undefined && (
        <div className="mb-3">
          <div className="flex items-center justify-between mb-1">
            <p className="text-xs text-gray-600">Sentiment</p>
            <p className={`text-sm font-bold ${
              call.sentimentAvg > 0.3
                ? 'text-green-600'
                : call.sentimentAvg > -0.3
                ? 'text-gray-600'
                : 'text-red-600'
            }`}>
              {(call.sentimentAvg * 100).toFixed(0)}
            </p>
          </div>
          <div className="w-full h-2 bg-gray-200 rounded-full overflow-hidden">
            <div
              className={`h-full transition-all ${
                call.sentimentAvg > 0.3
                  ? 'bg-green-600'
                  : call.sentimentAvg > -0.3
                  ? 'bg-gray-600'
                  : 'bg-red-600'
              }`}
              style={{ width: `${((call.sentimentAvg + 1) / 2) * 100}%` }}
            />
          </div>
        </div>
      )}

      {/* Cost estimate */}
      {call.costEstimate !== undefined && (
        <div className="flex items-center gap-2 text-xs text-gray-600 mb-3">
          <Zap size={14} />
          <span>Est. cost: ₹{call.costEstimate.toFixed(2)}</span>
        </div>
      )}

      {/* Quick actions */}
      <div className="grid grid-cols-2 gap-2">
        <button
          onClick={(e) => {
            e.stopPropagation();
            onListen?.();
          }}
          className="px-3 py-2 bg-blue-100 text-blue-700 rounded text-xs font-medium hover:bg-blue-200 transition-colors"
        >
          Listen
        </button>
        <button
          onClick={(e) => {
            e.stopPropagation();
            onTakeover?.();
          }}
          className="px-3 py-2 bg-red-100 text-red-700 rounded text-xs font-medium hover:bg-red-200 transition-colors"
        >
          Takeover
        </button>
      </div>
    </div>
  );
}
