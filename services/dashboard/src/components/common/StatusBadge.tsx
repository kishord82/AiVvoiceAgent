'use client';

import { classNames, getStatusColor } from '@/lib/utils';

interface StatusBadgeProps {
  status: string;
  className?: string;
}

export default function StatusBadge({ status, className }: StatusBadgeProps) {
  const color = getStatusColor(status);
  const label = status
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(' ');

  return (
    <span className={classNames('inline-block px-2.5 py-1 rounded-full text-xs font-medium', color, className)}>
      {label}
    </span>
  );
}
