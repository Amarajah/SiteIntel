'use client';

/**
 * Opportunities Component
 * 
 * Displays SEO opportunities detected by AI
 * Features:
 * - Priority ranking
 * - Impact/Effort indicators
 * - Expandable details
 * - Percentage of pages affected
 */

import { useState } from 'react';

interface Opportunity {
  id: string;
  rank: number;
  title: string;
  impact: string;
  effort: string;
  percentage: number;
  total_pages: number;
  affected_pages: number;
  recommendation: string;
}

interface OpportunitiesProps {
  opportunities: Opportunity[];
}

export default function Opportunities({ opportunities }: OpportunitiesProps) {
  const [expandedId, setExpandedId] = useState<string | null>(null);

  // Sort by rank (priority)
  const sortedOpportunities = [...opportunities].sort((a, b) => a.rank - b.rank);

  // Get impact color
  const getImpactColor = (impact: string) => {
    switch (impact?.toLowerCase()) {
      case 'high':
        return 'bg-danger text-white';
      case 'medium':
        return 'bg-warning text-white';
      case 'low':
        return 'bg-success text-white';
      default:
        return 'bg-gray text-white';
    }
  };

  // Get effort color
  const getEffortColor = (effort: string) => {
    switch (effort?.toLowerCase()) {
      case 'high':
        return 'bg-danger bg-opacity-10 text-white';
      case 'medium':
        return 'bg-warning bg-opacity-10 text-white';
      case 'low':
        return 'bg-success bg-opacity-10 text-white';
      default:
        return 'bg-gray-light text-gray';
    }
  };

  return (
    <div className="card">
      {/* Header */}
      <div className="mb-6">
        <h2 className="text-xl font-bold text-navy-blue mb-1">SEO Opportunities</h2>
        <p className="text-sm text-gray">
          {opportunities.length} improvement{opportunities.length !== 1 ? 's' : ''} identified • Prioritized by impact
        </p>
      </div>

      {/* Opportunities List */}
      <div className="space-y-4">
        {sortedOpportunities.map((opp) => (
          <div
            key={opp.id}
            className="border-l-4 border-navy-blue bg-white rounded-lg p-6 shadow-sm hover:shadow-md transition-shadow"
          >
            {/* Header Row */}
            <div className="flex items-start justify-between mb-4">
              <div className="flex-1">
                {/* Priority Badge */}
                <div className="inline-flex items-center gap-2 mb-3">
                  <span className="px-3 py-1 bg-navy-blue text-white rounded-full text-xs font-bold">
                    #{opp.rank} Priority
                  </span>
                  <span className={`px-3 py-1 rounded-full text-xs font-medium ${getImpactColor(opp.impact)}`}>
                    {opp.impact} Impact
                  </span>
                  <span className={`px-3 py-1 rounded-full text-xs font-medium ${getEffortColor(opp.effort)}`}>
                    {opp.effort} Effort
                  </span>
                </div>

                {/* Title */}
                <h3 className="text-lg font-bold text-navy-blue mb-2">
                  {opp.title}
                </h3>

                {/* Affected Pages */}
                <div className="flex items-center gap-4 text-sm text-gray">
                  <span>
                    <strong className="text-navy-blue">{opp.affected_pages}</strong> of {opp.total_pages} pages affected
                  </span>
                  <span className="text-gray">•</span>
                  <span>
                    <strong className="text-navy-blue">{opp.percentage}%</strong> of site
                  </span>
                </div>
              </div>
            </div>

            {/* Progress Bar */}
            <div className="mb-4">
              <div className="w-full bg-gray-light rounded-full h-2">
                <div
                  className="bg-navy-blue h-2 rounded-full transition-all"
                  style={{ width: `${opp.percentage}%` }}
                ></div>
              </div>
            </div>

            {/* Expandable Recommendation */}
            <div>
              <button
                onClick={() => setExpandedId(expandedId === opp.id ? null : opp.id)}
                className="text-sm font-medium text-navy-blue hover:underline mb-2"
              >
                {expandedId === opp.id ? '▼ Hide' : '▶ View'} Detailed Recommendation
              </button>

              {expandedId === opp.id && (
                <div className="mt-3 p-4 bg-opacity-5 rounded-lg border-l-4 border-navy-blue">
                  <p className="text-sm text-gray-dark leading-relaxed whitespace-pre-line">
                    {opp.recommendation || 'No detailed recommendation available'}
                  </p>
                </div>
              )}
            </div>
          </div>
        ))}

        {/* Empty State */}
        {sortedOpportunities.length === 0 && (
          <div className="text-center py-12">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-success bg-opacity-10 rounded-full mb-4">
              <svg className="w-8 h-8 text-success" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <h3 className="text-lg font-semibold text-navy-blue mb-2">
              No Opportunities Found
            </h3>
            <p className="text-gray">
              Great job! No critical SEO issues were detected.
            </p>
          </div>
        )}
      </div>
    </div>
  );
}