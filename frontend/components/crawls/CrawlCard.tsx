'use client';

/**
 * Crawl Card Component
 * 
 * Displays individual crawl with:
 * - Domain and status
 * - Page count and quality score
 * - Timestamp
 * - Action buttons (View, Delete, Re-crawl, Retry)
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

  // Calculate average quality score from opportunities data
  const avgQualityScore = crawl.opportunities?.length > 0 
    ? Math.round(crawl.opportunities.reduce((sum, opp) => sum + (opp.rank || 0), 0) / crawl.opportunities.length)
    : null;

  const handleDelete = async () => {
    setIsDeleting(true);
    try {
      await onDelete(crawl.id);
    } finally {
      setIsDeleting(false);
      setShowDeleteConfirm(false);
    }
  };

  const handleRecrawl = () => {
    onRecrawl(crawl.domain);
  };

  const handleRetry = () => {
    if (onRetry) {
      onRetry(crawl.id);
    }
  };

  // Format date
  const formattedDate = format(new Date(crawl.created_at), 'MMM dd, yyyy h:mm a');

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
        {crawl.status === 'completed' && (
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

        {/* Re-crawl (only for completed) */}
        {crawl.status === 'completed' && (
          <button
            onClick={handleRecrawl}
            className="btn btn-secondary text-sm"
          >
            Re-crawl
          </button>
        )}

        {/* Retry (only for failed) */}
        {crawl.status === 'failed' && onRetry && (
          <button
            onClick={handleRetry}
            className="btn btn-secondary text-sm"
          >
            Retry
          </button>
        )}

        {/* Delete */}
        {!showDeleteConfirm ? (
          <button
            onClick={() => setShowDeleteConfirm(true)}
            className="btn btn-secondary text-sm ml-auto text-red-600 hover:bg-red-50"
            disabled={isDeleting}
          >
            Delete
          </button>
        ) : (
          <div className="ml-auto flex items-center gap-2">
            <span className="text-sm text-gray">Are you sure?</span>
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