'use client';

/**
 * Crawl Card Component
 * 
 * Displays individual crawl with:
 * - Domain and status
 * - Page count and quality score
 * - Timestamp
 * - Smart action buttons based on crawl state
 */

import { useState } from 'react';
import Link from 'next/link';
import { format } from 'date-fns';
import StatusBadge from '../ui/StatusBadge';
import type { CrawlSession } from '@/types/api';

interface CrawlCardProps {
  crawl: CrawlSession;
  onDelete: (id: string) => void;
  onRecrawl: (domain: string) => void;
  onRetry?: (id: string) => void;
}

/**
 * Convert technical error messages to user-friendly text
 */
function getHumanErrorMessage(technicalError: string): string {
  const error = technicalError.toLowerCase();

  // Timeout errors
  if (error.includes('softtimelimitexceeded') || error.includes('timeout')) {
    return 'Crawl took too long to complete. Try reducing crawl depth or number of pages.';
  }

  // Network errors
  if (error.includes('connection') || error.includes('network') || error.includes('dns')) {
    return 'Could not connect to the website. Please check the URL and try again.';
  }

  // Permission/access errors
  if (error.includes('403') || error.includes('forbidden')) {
    return 'Access to this website was denied. The site may be blocking automated crawls.';
  }

  if (error.includes('404') || error.includes('not found')) {
    return 'The website or page could not be found. Please check the URL.';
  }

  if (error.includes('500') || error.includes('502') || error.includes('503')) {
    return 'The website is experiencing technical difficulties. Please try again later.';
  }

  // Rate limiting
  if (error.includes('rate limit') || error.includes('too many requests') || error.includes('429')) {
    return 'The website is limiting our requests. Please wait a few minutes before retrying.';
  }

  // SSL/Certificate errors
  if (error.includes('ssl') || error.includes('certificate')) {
    return 'There was a security certificate issue with the website.';
  }

  // General errors
  if (error.includes('invalid') || error.includes('malformed')) {
    return 'The website URL appears to be invalid. Please check and try again.';
  }

  // Default fallback for unknown errors
  return 'Something went wrong during the crawl. Please try again or contact support if the problem persists.';
}


export default function CrawlCard({ crawl, onDelete, onRecrawl, onRetry }: CrawlCardProps) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);

  const crawlAny = crawl as any;

  // Extract average quality score from executive summary
  const extractQualityScore = (summary: string | undefined): number | null => {
    if (!summary) return null;
    const match = summary.match(/average quality score of (\d+)\/100/i);
    return match ? parseInt(match[1]) : null;
  };

const avgQualityScore = extractQualityScore(crawlAny.executive_summary);

  const handleDelete = async () => {
    setIsDeleting(true);
    try {
      await onDelete(crawl.id);
    } finally {
      setIsDeleting(false);
      setShowDeleteConfirm(false);
    }
  };

  const handleRecrawl = async () => {
    // Check if domain is locked
    const isLocked = crawlAny.is_domain_locked;
    const lockExpiresAt = crawlAny.domain_lock_expires_at;
    
    if (isLocked && lockExpiresAt) {
      const expiresDate = new Date(lockExpiresAt);
      const now = new Date();
      const minutesLeft = Math.ceil((expiresDate.getTime() - now.getTime()) / 60000);
      
      if (minutesLeft > 0) {
        alert(`This domain was recently crawled. Please wait ${minutesLeft} more minutes before re-crawling.`);
        return;
      }
    }
    
    // If not locked, proceed
    onRecrawl(crawl.domain);
  };

  const handleRetryClassification = () => {
    if (onRetry) {
      onRetry(crawl.id);
    }
  };

  // Format date
  const formattedDate = format(new Date(crawl.created_at), 'MMM dd, yyyy h:mm a');

  // Get smart action button based on crawl state
  const getActionButton = () => {
    // Case 1: Crawl failed (0 pages) - Show Re-crawl
    if (crawl.status === 'failed' && crawl.pages_crawled === 0) {
      return (
        <button
          onClick={handleRecrawl}
          className="btn btn-secondary text-sm"
          title="Start a new crawl for this domain"
        >
          Re-crawl
        </button>
      );
    }

    // Case 2: Completed crawl but classification failed - Show Retry Classification
    if (
      crawl.status === 'completed' && 
      crawlAny.classification_status === 'failed' &&
      onRetry
    ) {
      return (
        <button
          onClick={handleRetryClassification}
          className="btn btn-warning text-sm"
          title="Retry AI classification for crawled pages"
        >
          Retry Classification
        </button>
      );
    }

    // Case 3: Completed & classified - Check domain lock for Re-crawl
    if (
      crawl.status === 'completed' && 
      crawlAny.classification_status === 'completed'
    ) {
      const isLocked = crawlAny.is_domain_locked;
      const lockExpiresAt = crawlAny.domain_lock_expires_at;
      
      if (isLocked && lockExpiresAt) {
        const expiresDate = new Date(lockExpiresAt);
        const now = new Date();
        const minutesLeft = Math.ceil((expiresDate.getTime() - now.getTime()) / 60000);
        
        if (minutesLeft > 0) {
          return (
            <button
              disabled
              className="btn btn-secondary text-sm opacity-50 cursor-not-allowed"
              title={`Domain locked. Re-crawl available in ${minutesLeft} minutes`}
            >
              Re-crawl ({minutesLeft}m)
            </button>
          );
        }
      }
      
      return (
        <button
          onClick={handleRecrawl}
          className="btn btn-secondary text-sm"
          title="Start a new crawl for this domain"
        >
          Re-crawl
        </button>
      );
    }

    // Case 4: Completed but no classification status - Show Re-crawl
    if (crawl.status === 'completed') {
      return (
        <button
          onClick={handleRecrawl}
          className="btn btn-secondary text-sm"
        >
          Re-crawl
        </button>
      );
    }

    return null;
  };

  return (
    <div className="card hover:shadow-md transition-shadow">
      {/* Header */}
      <div className="flex items-start justify-between mb-4">
        <div className="flex-1">
          <h3 className="text-lg font-semibold text-navy-blue mb-1">
            {crawl.domain}
          </h3>
          <div className="flex items-center gap-2 flex-wrap">
            <StatusBadge status={crawl.status} />
            {crawl.status === 'crawling' && (
              <span className="text-sm text-gray">
                {crawl.pages_crawled} pages found
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Metrics */}
      <div className="grid grid-cols-2 sm:grid-cols-3 gap-4 mb-4 pb-4 border-b border-gray-light">
        {/* Pages Count */}
        <div>
          <p className="text-xs text-gray mb-1">Pages Crawled</p>
          <p className="text-lg font-semibold text-navy-blue">
            {crawl.pages_crawled || 0}
          </p>
        </div>

        {/* Quality Score (if available) */}
        {avgQualityScore !== null && (
          <div>
            <p className="text-xs text-gray mb-1">Avg Quality</p>
            <p className="text-lg font-semibold text-navy-blue">
              {avgQualityScore}/100
            </p>
          </div>
        )}

        {/* Timestamp */}
        <div className="col-span-2 sm:col-span-1">
          <p className="text-xs text-gray mb-1">Created</p>
          <p className="text-sm text-gray-dark">{formattedDate}</p>
        </div>
      </div>

      {/* Error Message (if failed) */}
      {crawl.status === 'failed' && crawl.error_message && (
        <div className="mb-4 alert alert-danger">
          <p className="text-sm">
            <span className="font-medium">Error:</span> {getHumanErrorMessage(crawl.error_message)}
          </p>
        </div>
      )}

      {/* Actions */}
      <div className="flex items-center gap-2 flex-wrap">
        {/* View Results (only for completed) */}
        {crawl.status === 'completed' && crawl.pages_crawled > 0 && (
          <Link
            href={`/results/${crawl.id}`}
            className="btn btn-primary text-sm"
          >
            View Results
          </Link>
        )}

        {/* View Live (for in-progress) */}
        {crawl.status === 'crawling' && (
          <Link
            href={`/results/${crawl.id}`}
            className="btn btn-primary text-sm"
          >
            View Live
          </Link>
        )}

        {/* Smart Action Button */}
        {getActionButton()}

        {/* Delete */}
        {!showDeleteConfirm ? (
          <button
            onClick={() => setShowDeleteConfirm(true)}
            className="btn btn-secondary text-sm ml-auto text-red-600"
            disabled={isDeleting}
          >
            Delete
          </button>
        ) : (
          <div className="ml-auto flex items-center gap-2 min-h-10">
            <span className="text-sm text-gray-500">Are you sure?</span>
            <button
              onClick={handleDelete}
              disabled={isDeleting}
              className="btn btn-danger text-sm"
            >
              {isDeleting ? 'Deleting...' : 'Yes, Delete'}
            </button>
            <button
              onClick={() => setShowDeleteConfirm(false)}
              disabled={isDeleting}
              className="btn btn-secondary text-sm"
            >
              Cancel
            </button>
          </div>
        )}
      </div>
    </div>
  );
}