'use client';

import { formatTimestamp } from '@/lib/utils';
import { useEffect, useRef } from 'react';
import type { ConversationTurn, SentimentResult } from '@/types';

interface TranscriptPanelProps {
  turns: ConversationTurn[];
  isLoading?: boolean;
}

function getSentimentColor(sentiment?: SentimentResult): string {
  if (!sentiment) return 'text-gray-700';
  if (sentiment.label === 'positive') return 'text-green-700';
  if (sentiment.label === 'negative' || sentiment.label === 'frustrated') return 'text-red-700';
  if (sentiment.label === 'confused') return 'text-yellow-700';
  return 'text-gray-700';
}

export default function TranscriptPanel({ turns, isLoading }: TranscriptPanelProps) {
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [turns]);

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <p className="text-gray-500">Loading transcript...</p>
      </div>
    );
  }

  if (turns.length === 0) {
    return (
      <div className="flex items-center justify-center h-96">
        <p className="text-gray-500">No conversation yet</p>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-lg border border-gray-200 p-4 space-y-4 h-96 overflow-y-auto">
      {turns.map((turn) => (
        <div key={turn.id} className={`flex gap-3 ${turn.role === 'agent' ? 'justify-end' : ''}`}>
          {/* Avatar */}
          <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center text-xs font-bold text-white ${
            turn.role === 'agent' ? 'bg-blue-600' : 'bg-gray-400'
          }`}>
            {turn.role === 'agent' ? 'AI' : 'C'}
          </div>

          {/* Message bubble */}
          <div className={`flex-1 max-w-xs space-y-1 ${turn.role === 'agent' ? 'text-right' : ''}`}>
            <div className={`inline-block px-4 py-2 rounded-lg break-words ${
              turn.role === 'agent'
                ? 'bg-blue-100 text-blue-900'
                : 'bg-gray-100 text-gray-900'
            }`}>
              <p className="text-sm">{turn.text}</p>
            </div>

            {/* Sentiment & intent */}
            <div className="flex flex-col gap-1 text-xs text-gray-600">
              {turn.sentiment && (
                <p className={getSentimentColor(turn.sentiment)}>
                  {turn.sentiment.label} ({(turn.sentiment.confidence * 100).toFixed(0)}%)
                </p>
              )}
              {turn.intent && (
                <p className="text-blue-600">
                  Intent: {turn.intent.label}
                </p>
              )}
              <p className="text-gray-500">{formatTimestamp(turn.timestamp)}</p>
            </div>

            {/* Entities */}
            {turn.entities && turn.entities.length > 0 && (
              <div className="flex flex-wrap gap-1 mt-2">
                {turn.entities.map((entity, idx) => (
                  <span key={idx} className="bg-amber-100 text-amber-800 px-2 py-1 rounded text-xs">
                    {entity.type}: {entity.value}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      ))}
      <div ref={endRef} />
    </div>
  );
}
