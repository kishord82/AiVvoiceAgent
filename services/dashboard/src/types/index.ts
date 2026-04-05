// Tenant & Configuration
export interface Tenant {
  id: string;
  name: string;
  verticals: ('healthcare' | 'hospitality' | 'restaurant' | 'other')[];
  region: 'IN' | 'US' | 'EU';
  subscriptionTier: 'starter' | 'growth' | 'enterprise';
  complianceMode: 'standard' | 'dpdp' | 'hipaa';
  createdAt: string;
  updatedAt: string;
}

export interface TenantConfig {
  tenantId: string;
  preferredLLMProvider: 'openai' | 'anthropic' | 'local';
  maxConcurrentCalls: number;
  defaultTierStrategy: 'cost-optimized' | 'latency-optimized' | 'hybrid';
  recordingEncryption: 'aes256' | 'none';
  consentRequired: boolean;
  phiRedactionEnabled: boolean;
  auditLogRetentionDays: number;
}

// Conversation & Calls
export interface ConversationTurn {
  id: string;
  sessionId: string;
  role: 'caller' | 'agent';
  text: string;
  timestamp: string;
  duration: number; // milliseconds
  sentiment?: SentimentResult;
  entities?: Entity[];
  intent?: {
    label: string;
    confidence: number;
  };
}

export interface Entity {
  type: 'name' | 'phone' | 'email' | 'address' | 'date' | 'amount' | 'other';
  value: string;
  confidence: number;
}

export interface SentimentResult {
  score: number; // -1 to 1
  label: 'positive' | 'neutral' | 'negative' | 'frustrated' | 'confused';
  confidence: number;
  trend?: 'improving' | 'declining' | 'stable';
}

export interface CallSession {
  id: string;
  tenantId: string;
  callerId: string; // masked phone
  status: 'ringing' | 'connected' | 'in_progress' | 'supervised' | 'transferred' | 'completed' | 'failed' | 'abandoned';
  startTime: string;
  endTime?: string;
  duration?: number; // seconds
  currentIntent?: {
    label: string;
    confidence: number;
  };
  sentimentAvg?: number;
  sentimentTrend?: 'improving' | 'declining' | 'stable';
  llmTier: 0 | 1 | 2 | 3 | 'human';
  costEstimate?: number;
  transcriptTurns: ConversationTurn[];
  escalationReason?: string;
  supervisorId?: string;
  departmentId?: string;
}

export interface LiveCallData {
  session: CallSession;
  latency: {
    p50: number; // milliseconds
    p95: number;
    current: number;
    history: number[]; // last 10
  };
  realTimeMetrics: {
    interruptions: number;
    silences: number;
    fillerWords: number;
  };
  alerts: Alert[];
}

// Supervisor Actions
export type SupervisorAction = 'listen' | 'whisper' | 'pause' | 'takeover' | 'release';

export interface SupervisorCommand {
  action: SupervisorAction;
  callId: string;
  supervisorId: string;
  payload?: {
    whisperText?: string;
    reason?: string;
  };
  timestamp: string;
}

// Knowledge & Content
export interface KnowledgeEntry {
  id: string;
  tenantId: string;
  category: string;
  intent: string;
  query: string;
  answer: string;
  createdAt: string;
  updatedAt: string;
  confidence?: number;
  tags?: string[];
}

// Providers & Departments
export interface Provider {
  id: string;
  tenantId: string;
  name: string;
  phoneNumber: string;
  phoneticAlias?: string;
  department?: Department;
  schedule?: {
    dayOfWeek: number; // 0-6
    startTime: string; // HH:mm
    endTime: string;
  }[];
  isActive: boolean;
  createdAt: string;
}

export interface Department {
  id: string;
  tenantId: string;
  name: string;
  code: string;
  providers: Provider[];
  routingRule?: 'round-robin' | 'least-busy' | 'first-available' | 'skill-based';
  createdAt: string;
}

// Voice Personas
export interface VoicePersona {
  id: string;
  tenantId: string;
  name: string;
  description?: string;
  ttsProvider: 'sarvam' | 'openai' | 'google' | 'elevenlabs';
  voiceId: string;
  language: 'en' | 'hi' | 'te' | 'ta' | 'kn' | 'ml';
  speakingRate: number; // 0.5 to 2.0
  pitch: number; // 0.5 to 2.0
  greeting: string;
  fillerPhrases: string[];
  instructions?: string;
  createdAt: string;
}

// Analytics & Usage
export interface UsageRecord {
  tenantId: string;
  date: string;
  metric: 'calls' | 'minutes' | 'api_calls' | 'tokens_used';
  value: number;
  tier?: 0 | 1 | 2 | 3;
}

export interface UsageDailySummary {
  date: string;
  totalCalls: number;
  totalMinutes: number;
  averageLatency: number;
  averageSentiment: number;
  containmentRate: number; // percentage, 0-100
  escalationCount: number;
  costBreakdown: {
    tier0: number;
    tier1: number;
    tier2: number;
    tier3: number;
  };
}

// Alerts
export type AlertLevel = 'info' | 'yellow' | 'red' | 'critical';

export interface Alert {
  id: string;
  callId?: string;
  level: AlertLevel;
  message: string;
  code?: string;
  createdAt: string;
  dismissed?: boolean;
  metadata?: Record<string, unknown>;
}

// Feature Flags
export interface FeatureFlag {
  id: string;
  name: string;
  enabled: boolean;
  rolloutPercentage?: number;
  tenantOverrides?: Record<string, boolean>;
  createdAt: string;
  updatedAt: string;
}

// WebSocket Message Types
export type WebSocketMessage =
  | { type: 'session.started'; payload: CallSession }
  | { type: 'session.updated'; payload: Partial<CallSession> }
  | { type: 'session.ended'; payload: { sessionId: string; reason: string } }
  | { type: 'turn.added'; payload: ConversationTurn }
  | { type: 'sentiment.updated'; payload: { sessionId: string; sentiment: SentimentResult } }
  | { type: 'latency.updated'; payload: { sessionId: string; latency: number } }
  | { type: 'alert.new'; payload: Alert }
  | { type: 'alert.dismissed'; payload: { alertId: string } }
  | { type: 'supervisor.action'; payload: SupervisorCommand }
  | { type: 'connection.ready'; payload: { supervisorId: string } }
  | { type: 'error'; payload: { code: string; message: string } };

// Audit Log
export interface AuditLogEntry {
  id: string;
  tenantId: string;
  userId: string;
  action: string;
  resourceType: string;
  resourceId: string;
  changes?: Record<string, { before: unknown; after: unknown }>;
  timestamp: string;
  ipAddress?: string;
}

// API Response Wrapper
export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: {
    code: string;
    message: string;
  };
}
