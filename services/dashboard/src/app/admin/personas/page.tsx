'use client';

import { useState } from 'react';
import DashboardLayout from '@/components/layout/DashboardLayout';
import { usePersonas, useCreatePersona } from '@/hooks/useApi';
import { Plus, Edit2, Trash2, Volume2 } from 'lucide-react';
import LoadingSpinner from '@/components/common/LoadingSpinner';

export default function PersonasPage() {
  const tenantId = 'default-tenant';
  const { data: personas = [], isLoading } = usePersonas(tenantId);
  const createMutation = useCreatePersona();
  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({
    name: '',
    ttsProvider: 'sarvam' as const,
    voiceId: '',
    language: 'en' as const,
    speakingRate: 1.0,
    pitch: 1.0,
    greeting: '',
    fillerPhrases: [] as string[],
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await createMutation.mutateAsync({
        tenantId,
        data: {
          name: formData.name,
          ttsProvider: formData.ttsProvider,
          voiceId: formData.voiceId,
          language: formData.language,
          speakingRate: formData.speakingRate,
          pitch: formData.pitch,
          greeting: formData.greeting,
          fillerPhrases: formData.fillerPhrases,
        },
      });
      setShowForm(false);
      setFormData({
        name: '',
        ttsProvider: 'sarvam',
        voiceId: '',
        language: 'en',
        speakingRate: 1.0,
        pitch: 1.0,
        greeting: '',
        fillerPhrases: [],
      });
    } catch (error) {
      console.error('Failed to create persona:', error);
    }
  };

  return (
    <DashboardLayout title="Voice Persona Management" tenantName={tenantId}>
      <div className="flex items-center justify-between mb-6">
        <h2 className="text-lg font-semibold text-gray-900">Voice Personas</h2>
        <button
          onClick={() => setShowForm(!showForm)}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 transition-colors"
        >
          <Plus size={20} />
          New Persona
        </button>
      </div>

      {showForm && (
        <div className="bg-white rounded-lg border border-gray-200 p-6 mb-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">Create Voice Persona</h3>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Name</label>
                <input
                  type="text"
                  value={formData.name}
                  onChange={(e) => setFormData({ ...formData, name: e.target.value })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500"
                  required
                />
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">TTS Provider</label>
                <select
                  value={formData.ttsProvider}
                  onChange={(e) => setFormData({ ...formData, ttsProvider: e.target.value as any })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500"
                >
                  <option value="sarvam">Sarvam AI</option>
                  <option value="openai">OpenAI</option>
                  <option value="google">Google</option>
                  <option value="elevenlabs">ElevenLabs</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">Language</label>
                <select
                  value={formData.language}
                  onChange={(e) => setFormData({ ...formData, language: e.target.value as any })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500"
                >
                  <option value="en">English</option>
                  <option value="hi">Hindi</option>
                  <option value="te">Telugu</option>
                  <option value="ta">Tamil</option>
                  <option value="kn">Kannada</option>
                  <option value="ml">Malayalam</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Voice ID</label>
              <input
                type="text"
                value={formData.voiceId}
                onChange={(e) => setFormData({ ...formData, voiceId: e.target.value })}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500"
                required
              />
            </div>

            <div className="grid grid-cols-2 gap-4">
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Speaking Rate ({formData.speakingRate.toFixed(1)})
                </label>
                <input
                  type="range"
                  min="0.5"
                  max="2"
                  step="0.1"
                  value={formData.speakingRate}
                  onChange={(e) => setFormData({ ...formData, speakingRate: parseFloat(e.target.value) })}
                  className="w-full"
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-700 mb-1">
                  Pitch ({formData.pitch.toFixed(1)})
                </label>
                <input
                  type="range"
                  min="0.5"
                  max="2"
                  step="0.1"
                  value={formData.pitch}
                  onChange={(e) => setFormData({ ...formData, pitch: parseFloat(e.target.value) })}
                  className="w-full"
                />
              </div>
            </div>

            <div>
              <label className="block text-sm font-medium text-gray-700 mb-1">Greeting</label>
              <textarea
                value={formData.greeting}
                onChange={(e) => setFormData({ ...formData, greeting: e.target.value })}
                rows={2}
                className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-blue-500 resize-none"
                required
              />
            </div>

            <div className="flex gap-2 pt-4 border-t border-gray-200">
              <button
                type="submit"
                disabled={createMutation.isPending}
                className="px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors"
              >
                Create Persona
              </button>
              <button
                type="button"
                onClick={() => setShowForm(false)}
                className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg font-medium hover:bg-gray-50"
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
      ) : personas.length === 0 ? (
        <div className="bg-white rounded-lg border border-gray-200 p-12 text-center">
          <Volume2 size={48} className="mx-auto text-gray-300 mb-4" />
          <p className="text-gray-600">No voice personas created yet</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {personas.map((persona) => (
            <div key={persona.id} className="bg-white rounded-lg border border-gray-200 p-4">
              <div className="flex items-start justify-between mb-3">
                <div>
                  <h3 className="font-semibold text-gray-900">{persona.name}</h3>
                  <p className="text-xs text-gray-500">{persona.language.toUpperCase()}</p>
                </div>
                <div className="flex gap-1">
                  <button className="p-1 hover:bg-gray-100 rounded transition-colors">
                    <Edit2 size={16} className="text-gray-600" />
                  </button>
                  <button className="p-1 hover:bg-red-100 rounded transition-colors">
                    <Trash2 size={16} className="text-red-600" />
                  </button>
                </div>
              </div>

              <div className="space-y-2 text-sm mb-4">
                <div className="flex justify-between">
                  <span className="text-gray-600">Provider:</span>
                  <span className="font-medium text-gray-900 capitalize">{persona.ttsProvider}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Speed:</span>
                  <span className="font-medium text-gray-900">{persona.speakingRate.toFixed(1)}x</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-gray-600">Pitch:</span>
                  <span className="font-medium text-gray-900">{persona.pitch.toFixed(1)}x</span>
                </div>
              </div>

              <p className="text-sm text-gray-700 bg-gray-50 p-2 rounded mb-3">
                {persona.greeting}
              </p>

              <button className="w-full px-3 py-2 border border-gray-300 text-gray-700 rounded-lg text-sm font-medium hover:bg-gray-50 transition-colors flex items-center justify-center gap-2">
                <Volume2 size={16} />
                Preview
              </button>
            </div>
          ))}
        </div>
      )}
    </DashboardLayout>
  );
}
