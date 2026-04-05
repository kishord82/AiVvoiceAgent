import clsx from 'clsx';

export function classNames(...classes: (string | boolean | undefined | null)[]): string {
  return clsx(classes);
}

export function formatDuration(seconds: number): string {
  if (seconds < 60) {
    return `${Math.floor(seconds)}s`;
  }
  const minutes = Math.floor(seconds / 60);
  const remainingSeconds = Math.floor(seconds % 60);
  if (minutes < 60) {
    return `${minutes}m ${remainingSeconds}s`;
  }
  const hours = Math.floor(minutes / 60);
  const remainingMinutes = minutes % 60;
  return `${hours}h ${remainingMinutes}m`;
}

export function formatLatency(ms: number): string {
  return `${Math.round(ms)}ms`;
}

export function getLatencyColor(ms: number): string {
  if (ms < 800) return 'text-green-600';
  if (ms < 1200) return 'text-yellow-600';
  return 'text-red-600';
}

export function getLatencyBgColor(ms: number): string {
  if (ms < 800) return 'bg-green-50';
  if (ms < 1200) return 'bg-yellow-50';
  return 'bg-red-50';
}

export function formatSentiment(score: number): {
  label: string;
  color: string;
  bgColor: string;
} {
  if (score > 0.3) {
    return { label: 'Positive', color: 'text-green-600', bgColor: 'bg-green-50' };
  }
  if (score > -0.3) {
    return { label: 'Neutral', color: 'text-gray-600', bgColor: 'bg-gray-50' };
  }
  return { label: 'Negative', color: 'text-red-600', bgColor: 'bg-red-50' };
}

export function formatCurrency(amount: number, currency = 'USD'): string {
  const formatter = new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency,
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });
  return formatter.format(amount);
}

export function formatPhoneNumber(phone: string): string {
  // Mask all but last 4 digits for privacy
  if (phone.length <= 4) return phone;
  const lastFour = phone.slice(-4);
  const masked = '*'.repeat(phone.length - 4);
  return `${masked}${lastFour}`;
}

export function getTierColor(tier: 0 | 1 | 2 | 3 | 'human'): string {
  switch (tier) {
    case 0:
      return 'bg-green-100 text-green-800';
    case 1:
      return 'bg-blue-100 text-blue-800';
    case 2:
      return 'bg-orange-100 text-orange-800';
    case 3:
      return 'bg-red-100 text-red-800';
    case 'human':
      return 'bg-purple-100 text-purple-800';
    default:
      return 'bg-gray-100 text-gray-800';
  }
}

export function getTierLabel(tier: 0 | 1 | 2 | 3 | 'human'): string {
  switch (tier) {
    case 0:
      return 'Cache';
    case 1:
      return 'Mini';
    case 2:
      return 'Sonnet';
    case 3:
      return 'Extended';
    case 'human':
      return 'Human';
    default:
      return 'Unknown';
  }
}

export function getStatusColor(status: string): string {
  switch (status) {
    case 'ringing':
    case 'in_progress':
      return 'bg-blue-100 text-blue-800';
    case 'connected':
    case 'supervised':
      return 'bg-green-100 text-green-800';
    case 'paused':
      return 'bg-yellow-100 text-yellow-800';
    case 'transferred':
      return 'bg-purple-100 text-purple-800';
    case 'completed':
      return 'bg-gray-100 text-gray-800';
    case 'failed':
    case 'abandoned':
      return 'bg-red-100 text-red-800';
    default:
      return 'bg-gray-100 text-gray-800';
  }
}

export function getAlertColor(level: string): string {
  switch (level) {
    case 'info':
      return 'bg-blue-50 border-blue-200 text-blue-800';
    case 'yellow':
      return 'bg-yellow-50 border-yellow-200 text-yellow-800';
    case 'red':
      return 'bg-red-50 border-red-200 text-red-800';
    case 'critical':
      return 'bg-red-50 border-red-400 text-red-900';
    default:
      return 'bg-gray-50 border-gray-200 text-gray-800';
  }
}

export function formatTimestamp(timestamp: string): string {
  const date = new Date(timestamp);
  const now = new Date();
  const diffMs = now.getTime() - date.getTime();
  const diffSecs = Math.floor(diffMs / 1000);
  const diffMins = Math.floor(diffSecs / 60);
  const diffHours = Math.floor(diffMins / 60);
  const diffDays = Math.floor(diffHours / 24);

  if (diffSecs < 60) return 'just now';
  if (diffMins < 60) return `${diffMins}m ago`;
  if (diffHours < 24) return `${diffHours}h ago`;
  if (diffDays < 7) return `${diffDays}d ago`;

  return date.toLocaleDateString();
}

export function parseWebSocketMessage(data: string) {
  try {
    return JSON.parse(data);
  } catch {
    return null;
  }
}

export function generateCorrelationId(): string {
  return `${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;
}
