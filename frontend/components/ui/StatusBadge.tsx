'use client';

/**
 * Status Badge Component
 * 
 * Displays status with appropriate color using utility classes:
 * - pending/not_started: gray
 * - crawling/processing: info (blue)
 * - completed: success (green)
 * - failed: danger (red)
 * 
 * Usage:
 * <StatusBadge status="completed" />
 * <StatusBadge status="crawling" label="In Progress" />
 */

interface StatusBadgeProps {
  status: 'pending' | 'crawling' | 'completed' | 'failed' | 'not_started' | 'processing';
  label?: string;
  size?: 'sm' | 'md';
}

const STATUS_CONFIG = {
  pending: {
    label: 'Pending',
    badgeClass: 'badge-gray',
  },
  not_started: {
    label: 'Not Started',
    badgeClass: 'badge-gray',
  },
  crawling: {
    label: 'Crawling',
    badgeClass: 'badge-info',
  },
  processing: {
    label: 'Processing',
    badgeClass: 'badge-info',
  },
  completed: {
    label: 'Completed',
    badgeClass: 'badge-success',
  },
  failed: {
    label: 'Failed',
    badgeClass: 'badge-danger',
  },
};

export default function StatusBadge({ status, label, size = 'md' }: StatusBadgeProps) {
  const config = STATUS_CONFIG[status] || STATUS_CONFIG.pending;
  const displayLabel = label || config.label;

  return (
    <span className={`badge ${config.badgeClass}`}>
      {displayLabel}
    </span>
  );
}