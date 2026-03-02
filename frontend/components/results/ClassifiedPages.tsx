'use client';

/**
 * AI Classified Pages Component
 * 
 * Displays pages that were analyzed by AI with their classifications
 * Features:
 * - Quality score badges
 * - Filter by classification type
 * - Expandable cards for details
 * - Navy blue theme matching app design
 */

import { useState } from 'react';

interface ClassifiedPage {
  id: string;
  url: string;
  title: string;
  ai_content_type: string;
  content_depth: string;
  page_intent: string;
  quality_score: number;
  quality_band: string;
  seo_issues: string[];
  ai_summary: string;
  word_count: number;
}

interface ClassifiedPagesProps {
  pages: ClassifiedPage[];
}

export default function ClassifiedPages({ pages }: ClassifiedPagesProps) {
  const [filterType, setFilterType] = useState<string>('all');
  const [expandedPageId, setExpandedPageId] = useState<string | null>(null);

  // Calculate quality band consistently from score
  const calculateQualityBand = (score: number): string => {
    if (score >= 90) return 'Excellent';
    if (score >= 75) return 'Good';
    if (score >= 50) return 'Needs Work';
    return 'Poor';
  };

  // Get quality band color
  const getQualityColor = (band: string) => {
    switch (band?.toLowerCase()) {
      case 'excellent':
        return 'bg-success text-white';
      case 'good':
        return 'bg-navy-blue text-white';
      case 'needs work':
        return 'bg-warning text-white';
      case 'poor':
        return 'bg-danger text-white';
      default:
        return 'bg-gray text-white';
    }
  };

  // Format content type for display
  const formatContentType = (type: string) => {
    if (!type) return 'Unknown';
    return type.split('_').map(word => 
      word.charAt(0).toUpperCase() + word.slice(1)
    ).join(' ');
  };

  // Get unique content types for filter
  const contentTypes = ['all', ...new Set(pages.map(p => p.ai_content_type).filter(Boolean))];

  // Filter pages
  const filteredPages = filterType === 'all' 
    ? pages 
    : pages.filter(p => p.ai_content_type === filterType);

  // Sort by quality score (highest first)
  const sortedPages = [...filteredPages].sort((a, b) => b.quality_score - a.quality_score);

  return (
    <div className="card">
      {/* Header */}
      <div className="flex items-center justify-between mb-6">
        <div>
          <h2 className="text-xl font-bold text-navy-blue mb-1">AI Classified Pages</h2>
          <p className="text-sm text-gray">
            {pages.length} pages analyzed with AI
          </p>
        </div>
      </div>

      {/* Filter Tabs */}
      <div className="flex items-center gap-2 mb-6 overflow-x-auto pb-2">
        {contentTypes.map((type) => (
          <button
            key={type}
            onClick={() => setFilterType(type)}
            className={`px-4 py-2 rounded-full text-sm font-medium whitespace-nowrap transition-colors ${
              filterType === type
                ? 'bg-navy-blue text-white'
                : 'bg-gray-light text-gray hover:bg-gray-200'
            }`}
          >
            {type === 'all' ? 'All Pages' : formatContentType(type)}
          </button>
        ))}
      </div>

      {/* Pages Grid */}
      <div className="space-y-4">
        {sortedPages.map((page) => (
          <div
            key={page.id}
            className="border border-gray-light rounded-lg p-6 hover:shadow-md transition-shadow"
          >
            {/* Header Row */}
            <div className="flex items-start justify-between mb-4">
              <div className="flex-1">
                <a
                  href={page.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-navy-blue hover:underline font-semibold text-lg mb-2 block"
                >
                  {page.title}
                </a>
                <p className="text-sm text-gray truncate">{page.url}</p>
              </div>

              {/* Quality Score Badge */}
              <div className={`ml-4 px-4 py-2 rounded-lg ${getQualityColor(calculateQualityBand(page.quality_score))} font-bold text-center min-w-20`}>
                <div className="text-2xl">{page.quality_score}</div>
                <div className="text-xs uppercase tracking-wider">{calculateQualityBand(page.quality_score)}</div>
              </div>
            </div>

            {/* Metadata Pills */}
            <div className="flex items-center gap-2 mb-4 flex-wrap">
              {/* Content Type */}
              <span className="px-3 py-1 bg-navy-blue bg-opacity-10 text-white rounded-full text-xs font-medium">
                {formatContentType(page.ai_content_type)}
              </span>

              {/* Content Depth */}
              <span className="px-3 py-1 bg-gray-light text-gray-dark rounded-full text-xs font-medium">
                {page.content_depth ? page.content_depth.charAt(0).toUpperCase() + page.content_depth.slice(1) : 'Unknown'} Content
              </span>

              {/* Page Intent */}
              <span className="px-3 py-1 bg-gray-light text-gray-dark rounded-full text-xs font-medium">
                {page.page_intent ? page.page_intent.charAt(0).toUpperCase() + page.page_intent.slice(1) : 'Unknown'} Intent
              </span>

              {/* Word Count */}
              <span className="px-3 py-1 bg-gray-light text-gray-dark rounded-full text-xs font-medium">
                {page.word_count?.toLocaleString() || 0} words
              </span>
            </div>

            {/* SEO Issues */}
            {page.seo_issues && page.seo_issues.length > 0 && (
              <div className="mb-4">
                <p className="text-sm font-medium text-gray-dark mb-2">SEO Issues:</p>
                <div className="flex items-center gap-2 flex-wrap">
                  {page.seo_issues.map((issue, idx) => (
                    <span
                      key={idx}
                      className="px-3 py-1 bg-warning bg-opacity-10 text-white rounded-full text-xs font-medium"
                    >
                      {issue.split('_').join(' ')}
                    </span>
                  ))}
                </div>
              </div>
            )}

            {/* AI Summary - Collapsible */}
            <div>
              <button
                onClick={() => setExpandedPageId(expandedPageId === page.id ? null : page.id)}
                className="text-sm font-medium text-navy-blue hover:underline mb-2"
              >
                {expandedPageId === page.id ? '▼ Hide' : '▶ View'} AI Analysis
              </button>

              {expandedPageId === page.id && (
                <div className="mt-2 p-4 bg-gray-50 rounded-lg">
                  <p className="text-sm text-gray-dark leading-relaxed whitespace-pre-line">
                    {page.ai_summary || 'No AI summary available'}
                  </p>
                </div>
              )}
            </div>
          </div>
        ))}

        {/* Empty State */}
        {sortedPages.length === 0 && (
          <div className="text-center py-12">
            <div className="text-gray mb-2">No pages found for this filter</div>
            <button
              onClick={() => setFilterType('all')}
              className="text-sm text-navy-blue hover:underline"
            >
              Show all pages
            </button>
          </div>
        )}
      </div>
    </div>
  );
}