'use client';

import { useState } from 'react';
import { Headphones, Mic, Pause, Hand, Play, Send } from 'lucide-react';
import { classNames } from '@/lib/utils';

interface SupervisorControlsProps {
  mode: 'listen' | 'whisper' | 'active';
  isLoading?: boolean;
  onListen?: () => void;
  onWhisper?: (text: string) => void;
  onPause?: () => void;
  onTakeover?: () => void;
  onRelease?: () => void;
}

export default function SupervisorControls({
  mode,
  isLoading = false,
  onListen,
  onWhisper,
  onPause,
  onTakeover,
  onRelease,
}: SupervisorControlsProps) {
  const [whisperText, setWhisperText] = useState('');
  const [showWhisperInput, setShowWhisperInput] = useState(false);
  const [showTakeoverConfirm, setShowTakeoverConfirm] = useState(false);

  const handleWhisper = () => {
    if (whisperText.trim()) {
      onWhisper?.(whisperText);
      setWhisperText('');
      setShowWhisperInput(false);
    }
  };

  const handleTakeover = () => {
    onTakeover?.();
    setShowTakeoverConfirm(false);
  };

  return (
    <div className="space-y-3">
      <div className="text-sm font-medium text-gray-700 flex items-center justify-between">
        <span>Supervisor Controls</span>
        <span className={classNames(
          'px-2 py-1 rounded text-xs font-medium',
          mode === 'listen' && 'bg-blue-100 text-blue-800',
          mode === 'whisper' && 'bg-yellow-100 text-yellow-800',
          mode === 'active' && 'bg-red-100 text-red-800'
        )}>
          {mode.charAt(0).toUpperCase() + mode.slice(1)}
        </span>
      </div>

      {/* Main controls */}
      <div className="grid grid-cols-2 gap-2">
        <button
          onClick={onListen}
          disabled={isLoading || mode === 'listen'}
          className={classNames(
            'flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium text-sm transition-colors',
            mode === 'listen'
              ? 'bg-blue-600 text-white'
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200 disabled:opacity-50'
          )}
        >
          <Headphones size={16} />
          Listen
        </button>

        <button
          onClick={() => setShowWhisperInput(!showWhisperInput)}
          disabled={isLoading || mode === 'active'}
          className={classNames(
            'flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium text-sm transition-colors',
            mode === 'whisper'
              ? 'bg-yellow-600 text-white'
              : 'bg-gray-100 text-gray-700 hover:bg-gray-200 disabled:opacity-50'
          )}
        >
          <Mic size={16} />
          Whisper
        </button>

        <button
          onClick={onPause}
          disabled={isLoading || mode === 'active'}
          className="flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium text-sm bg-gray-100 text-gray-700 hover:bg-gray-200 disabled:opacity-50 transition-colors"
        >
          <Pause size={16} />
          Pause
        </button>

        {mode === 'active' ? (
          <button
            onClick={onRelease}
            disabled={isLoading}
            className="flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium text-sm bg-green-600 text-white hover:bg-green-700 disabled:opacity-50 transition-colors"
          >
            <Play size={16} />
            Release
          </button>
        ) : (
          <button
            onClick={() => setShowTakeoverConfirm(true)}
            disabled={isLoading}
            className="flex items-center justify-center gap-2 px-4 py-3 rounded-lg font-medium text-sm bg-red-600 text-white hover:bg-red-700 disabled:opacity-50 transition-colors"
          >
            <Hand size={16} />
            Takeover
          </button>
        )}
      </div>

      {/* Whisper input */}
      {showWhisperInput && (
        <div className="space-y-2">
          <textarea
            value={whisperText}
            onChange={(e) => setWhisperText(e.target.value)}
            placeholder="What would you like to whisper to the agent?"
            className="w-full px-3 py-2 border border-gray-300 rounded-lg text-sm focus:ring-2 focus:ring-yellow-500 focus:border-transparent resize-none"
            rows={2}
          />
          <div className="flex gap-2">
            <button
              onClick={handleWhisper}
              disabled={!whisperText.trim() || isLoading}
              className="flex-1 flex items-center justify-center gap-2 px-3 py-2 bg-yellow-600 text-white rounded-lg font-medium text-sm hover:bg-yellow-700 disabled:opacity-50 transition-colors"
            >
              <Send size={16} />
              Send
            </button>
            <button
              onClick={() => {
                setShowWhisperInput(false);
                setWhisperText('');
              }}
              className="px-3 py-2 border border-gray-300 text-gray-700 rounded-lg font-medium text-sm hover:bg-gray-50 transition-colors"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      {/* Takeover confirmation */}
      {showTakeoverConfirm && (
        <div className="border-2 border-red-200 bg-red-50 p-3 rounded-lg space-y-3">
          <p className="text-sm text-red-800 font-medium">Take control of this call?</p>
          <div className="flex gap-2">
            <button
              onClick={handleTakeover}
              disabled={isLoading}
              className="flex-1 px-3 py-2 bg-red-600 text-white rounded-lg font-medium text-sm hover:bg-red-700 disabled:opacity-50 transition-colors"
            >
              Confirm Takeover
            </button>
            <button
              onClick={() => setShowTakeoverConfirm(false)}
              className="px-3 py-2 border border-red-300 text-red-700 rounded-lg font-medium text-sm hover:bg-red-100 transition-colors"
            >
              Cancel
            </button>
          </div>
        </div>
      )}

      <p className="text-xs text-gray-500 text-center">
        All supervisor actions are logged and audited
      </p>
    </div>
  );
}
