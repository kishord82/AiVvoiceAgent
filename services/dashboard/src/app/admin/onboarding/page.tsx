'use client';

import { useState } from 'react';
import DashboardLayout from '@/components/layout/DashboardLayout';
import { Upload, ChevronRight, Check } from 'lucide-react';

type OnboardingStep = 1 | 2 | 3 | 4 | 5;

export default function OnboardingPage() {
  const [currentStep, setCurrentStep] = useState<OnboardingStep>(1);
  const [uploadedFile, setUploadedFile] = useState<File | null>(null);
  const [parsedData, setParsedData] = useState<{ providers: number; departments: number; knowledge: number } | null>(null);

  const steps = [
    { number: 1, title: 'Upload CSV', description: 'Upload your data file' },
    { number: 2, title: 'Review Data', description: 'Verify parsed entries' },
    { number: 3, title: 'Configure Persona', description: 'Set voice settings' },
    { number: 4, title: 'Test Scenarios', description: 'Run sample calls' },
    { number: 5, title: 'Go Live', description: 'Launch to production' },
  ];

  const handleFileUpload = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setUploadedFile(file);
      // Simulate parsing
      setParsedData({
        providers: Math.floor(Math.random() * 50) + 10,
        departments: Math.floor(Math.random() * 5) + 1,
        knowledge: Math.floor(Math.random() * 200) + 50,
      });
    }
  };

  return (
    <DashboardLayout title="CSV Onboarding Wizard" tenantName="Demo Tenant">
      {/* Progress bar */}
      <div className="mb-8">
        <div className="flex justify-between mb-4">
          {steps.map((step) => (
            <div
              key={step.number}
              className="flex-1 flex flex-col items-center"
              onClick={() => setCurrentStep(step.number as OnboardingStep)}
            >
              <div
                className={`w-10 h-10 rounded-full flex items-center justify-center font-bold mb-2 cursor-pointer transition-all ${
                  step.number < currentStep
                    ? 'bg-green-600 text-white'
                    : step.number === currentStep
                    ? 'bg-blue-600 text-white'
                    : 'bg-gray-200 text-gray-700'
                }`}
              >
                {step.number < currentStep ? <Check size={20} /> : step.number}
              </div>
              <p className="text-xs font-medium text-gray-900 text-center">{step.title}</p>
            </div>
          ))}
        </div>

        {/* Connecting line */}
        <div className="h-1 bg-gray-200 rounded-full overflow-hidden">
          <div
            className="h-full bg-blue-600 transition-all"
            style={{ width: `${((currentStep - 1) / 4) * 100}%` }}
          />
        </div>
      </div>

      {/* Step content */}
      <div className="bg-white rounded-lg border border-gray-200 p-8">
        {/* Step 1: Upload CSV */}
        {currentStep === 1 && (
          <div className="max-w-2xl mx-auto">
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Upload Your Data</h2>
            <p className="text-gray-600 mb-6">
              Upload a CSV file containing providers, departments, and knowledge base entries
            </p>

            <div className="border-2 border-dashed border-gray-300 rounded-lg p-8 text-center hover:border-blue-500 transition-colors">
              <Upload size={48} className="mx-auto text-gray-400 mb-3" />
              <p className="text-gray-900 font-medium mb-1">Drag and drop your CSV file here</p>
              <p className="text-gray-600 text-sm mb-4">or</p>
              <label className="inline-block px-4 py-2 bg-blue-600 text-white rounded-lg font-medium cursor-pointer hover:bg-blue-700 transition-colors">
                Select File
                <input
                  type="file"
                  accept=".csv"
                  onChange={handleFileUpload}
                  className="hidden"
                />
              </label>
            </div>

            {uploadedFile && (
              <div className="mt-6 p-4 bg-green-50 border border-green-200 rounded-lg">
                <p className="text-green-800 font-medium">✓ {uploadedFile.name} uploaded</p>
                <p className="text-green-700 text-sm mt-1">Ready to review and parse</p>
              </div>
            )}
          </div>
        )}

        {/* Step 2: Review Data */}
        {currentStep === 2 && parsedData && (
          <div className="max-w-2xl mx-auto">
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Review Parsed Data</h2>
            <p className="text-gray-600 mb-6">We found and parsed the following entries:</p>

            <div className="grid grid-cols-3 gap-4 mb-8">
              <div className="bg-blue-50 p-6 rounded-lg">
                <p className="text-gray-600 text-sm mb-1">Providers</p>
                <p className="text-3xl font-bold text-blue-600">{parsedData.providers}</p>
              </div>
              <div className="bg-green-50 p-6 rounded-lg">
                <p className="text-gray-600 text-sm mb-1">Departments</p>
                <p className="text-3xl font-bold text-green-600">{parsedData.departments}</p>
              </div>
              <div className="bg-purple-50 p-6 rounded-lg">
                <p className="text-gray-600 text-sm mb-1">Knowledge Entries</p>
                <p className="text-3xl font-bold text-purple-600">{parsedData.knowledge}</p>
              </div>
            </div>

            <div className="bg-gray-50 p-4 rounded-lg mb-8">
              <p className="text-sm text-gray-700">
                Review the data in the admin section before proceeding. Any formatting errors will be highlighted.
              </p>
            </div>
          </div>
        )}

        {/* Step 3: Configure Persona */}
        {currentStep === 3 && (
          <div className="max-w-2xl mx-auto">
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Configure Voice Persona</h2>
            <p className="text-gray-600 mb-6">Select or customize the voice assistant personality</p>

            <div className="grid grid-cols-2 gap-4 mb-8">
              {['Professional', 'Friendly', 'Formal', 'Casual'].map((style) => (
                <button
                  key={style}
                  className="p-4 border-2 border-gray-200 rounded-lg hover:border-blue-500 hover:bg-blue-50 transition-all text-left"
                >
                  <p className="font-medium text-gray-900">{style}</p>
                  <p className="text-sm text-gray-600 mt-1">
                    {style === 'Professional' && 'Formal, efficient tone'}
                    {style === 'Friendly' && 'Warm, conversational tone'}
                    {style === 'Formal' && 'Respectful, structured tone'}
                    {style === 'Casual' && 'Relaxed, approachable tone'}
                  </p>
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Step 4: Test Scenarios */}
        {currentStep === 4 && (
          <div className="max-w-2xl mx-auto">
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Test Call Scenarios</h2>
            <p className="text-gray-600 mb-6">Run sample calls to validate the setup</p>

            <div className="space-y-3">
              {['General Inquiry', 'Booking Request', 'Technical Issue', 'Complaint'].map((scenario) => (
                <button
                  key={scenario}
                  className="w-full p-4 border border-gray-300 rounded-lg text-left hover:border-blue-500 hover:bg-blue-50 transition-all flex items-center justify-between"
                >
                  <span className="font-medium text-gray-900">{scenario}</span>
                  <ChevronRight size={20} className="text-gray-400" />
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Step 5: Go Live */}
        {currentStep === 5 && (
          <div className="max-w-2xl mx-auto text-center">
            <div className="w-16 h-16 bg-green-100 rounded-full flex items-center justify-center mx-auto mb-4">
              <Check size={32} className="text-green-600" />
            </div>
            <h2 className="text-2xl font-bold text-gray-900 mb-2">Ready to Go Live!</h2>
            <p className="text-gray-600 mb-8">
              All configurations have been validated. Your AI voice assistant is ready for production.
            </p>

            <button className="px-6 py-3 bg-green-600 text-white rounded-lg font-medium hover:bg-green-700 transition-colors">
              Launch to Production
            </button>
          </div>
        )}

        {/* Navigation buttons */}
        <div className="flex gap-4 mt-8 pt-8 border-t border-gray-200">
          <button
            onClick={() => setCurrentStep(Math.max(1, currentStep - 1) as OnboardingStep)}
            disabled={currentStep === 1}
            className="px-4 py-2 border border-gray-300 text-gray-700 rounded-lg font-medium hover:bg-gray-50 disabled:opacity-50 transition-colors"
          >
            Previous
          </button>
          <div className="flex-1" />
          <button
            onClick={() => setCurrentStep(Math.min(5, currentStep + 1) as OnboardingStep)}
            disabled={currentStep === 5 || (currentStep === 1 && !uploadedFile)}
            className="px-4 py-2 bg-blue-600 text-white rounded-lg font-medium hover:bg-blue-700 disabled:opacity-50 transition-colors flex items-center gap-2"
          >
            Next
            <ChevronRight size={20} />
          </button>
        </div>
      </div>
    </DashboardLayout>
  );
}
