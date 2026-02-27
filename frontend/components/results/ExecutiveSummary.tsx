'use client';

/**
 * Executive Summary Component
 * Displays AI-generated summary and key metrics at top of results page
 */

interface ExecutiveSummaryProps {
  summary: string;
  pagesCrawled: number;
  opportunitiesFound: number;
  domain: string;
}

export default function ExecutiveSummary({
  summary,
  pagesCrawled,
  opportunitiesFound,
  domain
}: ExecutiveSummaryProps) {
  
  // Extract average quality from summary text
  const extractQualityScore = (summary: string): number | null => {
    const match = summary.match(/average quality score of (\d+)\/100/i);
    return match ? parseInt(match[1]) : null;
  };

  // Extract quality score from summary
  const averageQuality = extractQualityScore(summary);

  // Helper to bold numbers and important metrics in summary
  const formatSummaryWithBoldNumbers = (text: string) => {
    // Split by sentences/phrases and process
    const parts = text.split(/(\d+(?:\.\d+)?(?:\/\d+)?%?|\b(?:good|excellent|poor|needs work|below-average|average|Flesch|readability|score)\b)/gi);
    
    return parts.map((part, index) => {
      // Check if it's a number, percentage, or quality word
      if (/^\d+(?:\.\d+)?(?:\/\d+)?%?$/.test(part) || 
          /^(good|excellent|poor|needs work|below-average|average|Flesch|readability|score)$/i.test(part)) {
        return <strong key={index} className="font-bold text-navy-blue">{part}</strong>;
      }
      return <span key={index}>{part}</span>;
    });
  };

  return (
    <div className="space-y-6">
      {/* Key Metrics Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        {/* Pages Analyzed */}
        <div className="card">
          <div className="text-sm text-gray mb-1">Pages Analyzed</div>
          <div className="text-3xl font-bold text-navy-blue">{pagesCrawled}</div>
        </div>

        {/* Opportunities Found */}
        <div className="card">
          <div className="text-sm text-gray mb-1">Opportunities Found</div>
          <div className="text-3xl font-bold text-navy-blue">{opportunitiesFound}</div>
        </div>

        {/* Average Quality */}
        {averageQuality !== undefined && (
          <div className="card">
            <div className="text-sm text-gray mb-1">Average Quality</div>
            <div className="flex items-baseline gap-2">
              <div className="text-3xl font-bold text-navy-blue">{averageQuality}</div>
              <div className="text-sm text-gray">/100</div>
            </div>
          </div>
        )}
      </div>

      {/* Executive Summary Card */}
      <div className="card">
        <div className="flex items-start gap-3 mb-4">
          <div className="shrink-0 w-10 h-10 bg-navy-blue rounded-lg flex items-center justify-center">
            <svg className="w-6 h-6 text-white" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
            </svg>
          </div>
          <div className="flex-1">
            <h2 className="text-xl font-bold text-navy-blue mb-1">Executive Summary</h2>
            <p className="text-sm text-gray">AI-powered analysis of {domain}</p>
          </div>
        </div>

        <div className="prose prose-sm max-w-none">
          <p className="text-gray-dark leading-relaxed whitespace-pre-wrap">
            {formatSummaryWithBoldNumbers(summary)}
          </p>
        </div>
      </div>
    </div>
  );
}