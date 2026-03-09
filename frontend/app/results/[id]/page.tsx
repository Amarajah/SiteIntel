'use client';

/**
 * Results Page
 * * Features:
 * - Stable WebSocket & Polling logic
 * - Automatic fallback to polling on WS failure
 * - Memoized callbacks to prevent re-render cycles
 */

import { getAccessToken } from '@/lib/api';
import { useEffect, useState, useCallback, useMemo } from 'react';
import { useParams, useRouter } from 'next/navigation';
import Link from 'next/link';
import ProtectedRoute from '@/components/layout/ProtectedRoute';
import ExecutiveSummary from '@/components/results/ExecutiveSummary';
import PageInventoryTable from '@/components/results/PageInventoryTable';
import ClassifiedPages from '@/components/results/ClassifiedPages';
import Opportunities from '@/components/results/Opportunities';
import useWebSocket from '@/lib/hooks/useWebSocket';
import usePolling from '@/lib/hooks/usePolling';
import { crawlsAPI } from '@/lib/api';
import type { InsightsResponse } from '@/types/api';

export default function ResultsPage() {
  return (
    <ProtectedRoute>
      <ResultsContent />
    </ProtectedRoute>
  );
}

function ResultsContent() {
  const params = useParams();
  const router = useRouter();
  const crawlId = params.id as string;

  const [insights, setInsights] = useState<InsightsResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  
  const [currentStep, setCurrentStep] = useState<string>('Initializing...');
  const [pagesCrawled, setPagesCrawled] = useState<number>(0);
  const [isComplete, setIsComplete] = useState(false);
  const [pages, setPages] = useState<any[]>([]);
  const [isDownloadingPDF, setIsDownloadingPDF] = useState(false);

  const getStepMessage = useCallback((
    status: string | undefined, 
    classification: string | undefined, 
    opportunity: string | undefined
  ): string => {
      // 1. High Priority: AI/Opportunity detection
      if (opportunity === 'processing') return 'Detecting opportunities...';
      if (classification === 'processing') return 'Analyzing pages with AI...';
      
      // 2. Medium Priority: Crawling
      if (status === 'crawling') return 'Crawling pages...';
      
      // 3. Status logic for transitions
      if (status === 'completed' && (classification === 'pending' || classification === 'not_started')) {
          return 'Queueing AI Analysis...';
      }
      
      if (status === 'pending' || classification === 'pending') return 'Preparing analysis...';
      
      return 'Initializing...';
  }, []);

  /**
   * 1. INITIAL FETCH LOGIC
   * Fetch both detail (domain/dates/pages) and insights (classification/opportunities)
   */
  const fetchInsights = useCallback(async () => {
    if (!crawlId) return;
    try {
      // Fetch both endpoints in parallel
      const [detailResponse, insightsResponse, pagesResponse] = await Promise.all([
        crawlsAPI.get(crawlId),
        crawlsAPI.insights(crawlId),
        crawlsAPI.pages(crawlId),
      ]);
      
      if (detailResponse.data && insightsResponse.data) {
        // Merge both responses
        const mergedData = {
          ...detailResponse.data,
          ...insightsResponse.data
        };
        setInsights(mergedData as any);

        // Set pages
        if (pagesResponse.data) {
          const pagesData = Array.isArray(pagesResponse.data) 
            ? pagesResponse.data 
            : (pagesResponse.data as any).results || [];
          setPages(pagesData);
        }
                
        // Update step from detail response
        const detail = detailResponse.data as any;
        setCurrentStep(getStepMessage(
          detail.status, 
          detail.classification_status, 
          detail.opportunity_status
        ));

        if (detail.classification_status === 'completed' && detail.opportunity_status === 'completed') {
          setIsComplete(true);
          setCurrentStep('Complete');
        }
      }
    } catch (err) {
      setError('Failed to load crawl results');
    } finally {
      setIsLoading(false);
    }
  }, [crawlId, getStepMessage]);

  /**
   * 2. WEBSOCKET CALLBACKS
   * Memoized to prevent useWebSocket from seeing "new" callbacks on every render
   */
  const wsCallbacks = useMemo(() => ({
    onAuthSuccess: () => console.log('WebSocket authenticated'),
    onCrawlStarted: (data: any) => {
      setCurrentStep('Crawling pages...');
      setPagesCrawled(data.pages_crawled || 0);
    },
    onCrawlCompleted: (data: any) => {
      setCurrentStep(`Crawled ${data.pages_crawled} pages`);
      setPagesCrawled(data.pages_crawled || 0);
    },
    onClassificationStarted: () => setCurrentStep('Analyzing pages with AI...'),
    onClassificationCompleted: (data: any) => {
      setCurrentStep(`Analyzed ${data.pages_classified} pages`);
    },
    onOpportunitiesStarted: () => setCurrentStep('Detecting opportunities...'),
    onOpportunitiesCompleted: () => setCurrentStep('Analysis complete!'),
    onAllComplete: () => {
      setIsComplete(true);
      fetchInsights();
    },
    onError: (data: any) => {
      setError(data.message || 'WebSocket error occurred');
    },
  }), [fetchInsights]); // Only changes if fetchInsights changes

  const { isConnected, error: wsError } = useWebSocket(crawlId, wsCallbacks);

  /**
   * 3. POLLING FALLBACK LOGIC
   * Only enabled if WebSocket is disconnected/errored AND crawl isn't finished
   */

  const isInProgress = !insights 
    || insights.classification_status !== 'completed' 
    || insights.opportunity_status !== 'completed';
  const shouldPoll = Boolean(isInProgress && (!isConnected || wsError));
  
  const pollingFetcher = useCallback(() => crawlsAPI.insights(crawlId), [crawlId]);

  usePolling<InsightsResponse>(pollingFetcher, {
    interval: 10000,
    enabled: shouldPoll && !isComplete,
    onSuccess: (response) => {
      setInsights(response);
      
      // Use the helper. 
      // We cast response as any temporarily if type is missing 'status'
      const data = response as any; 
      const nextStep = getStepMessage(
        data.status, 
        data.classification_status, 
        data.opportunity_status
      );
      setCurrentStep(nextStep);

      if (data.classification_status === 'completed' && data.opportunity_status === 'completed') {
        setIsComplete(true);
      }
    },
  });

  // Load initial data on mount
  useEffect(() => {
    fetchInsights();
  }, [fetchInsights]);

  // Add state for copy feedback
  const [copied, setCopied] = useState(false);

  // Add copy function
  const handleCopyShareLink = async () => {
    const shareUrl = `${window.location.origin}/share/${(insights as any)?.share_token}`;
    
    try {
      await navigator.clipboard.writeText(shareUrl);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch (err) {
      alert('Failed to copy link');
    }
  };

  // Download PDF report
  const handleDownloadPDF = async () => {
    setIsDownloadingPDF(true);
    try {
      const response = await fetch(`http://localhost:3002/api/crawls/${crawlId}/export-pdf/`, {
        headers: {
          'Authorization': `Bearer ${getAccessToken()}`
        }
      });

      if (!response.ok) {
        const error = await response.json();
        alert(error.message || 'Failed to generate PDF');
        return;
      }

      const blob = await response.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `siteintel-report-${insights?.domain}-${new Date().toISOString().split('T')[0]}.pdf`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
    } catch (error) {
      console.error('PDF download failed:', error);
      alert('Failed to download PDF. Please try again.');
    } finally {
      setIsDownloadingPDF(false);
    }
  };

  // --- RENDER LOGIC ---

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="spinner border-navy-blue w-8 h-8 mb-4 mx-auto"></div>
          <p className="text-gray">Loading results...</p>
        </div>
      </div>
    );
  }

  if (error && !insights) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4">
        <div className="card max-w-md w-full text-center">
          <div className="text-red-600 mb-4">
            <svg className="w-12 h-12 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <h3 className="text-lg font-semibold text-navy-blue mb-2">Failed to Load Results</h3>
          <p className="text-gray mb-6">{error}</p>
          <div className="flex gap-2 justify-center">
            <button onClick={fetchInsights} className="btn btn-secondary text-sm">Retry</button>
            <Link href="/dashboard" className="btn btn-primary text-sm">Back to Dashboard</Link>
          </div>
        </div>
      </div>
    );
  }

  if (!isComplete && (isInProgress || !insights)) {
    return (
      <div className="min-h-screen bg-gray-50">
        <header className="bg-white border-b border-gray-light">
          <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div className="flex items-center justify-between h-16">
              <Link href="/dashboard" className="text-navy-blue hover:text-navy-blue-light text-sm">
                ← Back to Dashboard
              </Link>
            </div>
          </div>
        </header>

        <main className="max-w-4xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
          <div className="text-center mb-8">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-navy-blue rounded-full mb-4">
              <div className="spinner border-white w-8 h-8"></div>
            </div>
            <h1 className="text-2xl font-bold text-navy-blue mb-2">Analyzing Website</h1>
            <p className="text-gray">Please wait while we analyze your website...</p>
          </div>

          <div className="card">
            <div className="text-center">
              <p className="text-lg font-medium text-navy-blue mb-2">{currentStep}</p>
              {pagesCrawled > 0 && <p className="text-sm text-gray mb-4">{pagesCrawled} pages found</p>}

              <div className="flex items-center justify-center gap-2 text-xs text-gray mt-6">
                {isConnected ? (
                  <><span className="w-2 h-2 bg-success rounded-full"></span>Connected (Live Updates)</>
                ) : shouldPoll ? (
                  <><span className="w-2 h-2 bg-warning rounded-full"></span>Polling for Updates</>
                ) : (
                  <><span className="w-2 h-2 bg-gray rounded-full"></span>Checking Status...</>
                )}
              </div>
            </div>

            <div className="mt-8 space-y-3">
              {/* Step 1: Crawling */}
              <div className={`flex items-center ${(insights as any)?.status === 'completed' || pagesCrawled > 0 ? 'text-navy-blue' : 'text-gray'}`}>
                <div className={`w-6 h-6 rounded-full flex items-center justify-center mr-3 ${(insights as any)?.status === 'completed' || pagesCrawled > 0 ? 'bg-navy-blue text-white' : 'bg-gray-light'}`}>
                  {(insights as any)?.status === 'completed' || pagesCrawled > 0 ? '✓' : '1'}
                </div>
                <span className="text-sm font-medium">Crawling Website</span>
              </div>

              {/* Step 2: AI Analysis */}
              <div className={`flex items-center ${(insights as any)?.classification_status === 'completed' ? 'text-navy-blue' : (insights as any)?.classification_status === 'processing' ? 'text-navy-blue' : 'text-gray'}`}>
                <div className={`w-6 h-6 rounded-full flex items-center justify-center mr-3 ${(insights as any)?.classification_status === 'completed' ? 'bg-navy-blue text-white' : (insights as any)?.classification_status === 'processing' ? 'bg-navy-blue text-white' : 'bg-gray-light'}`}>
                  {(insights as any)?.classification_status === 'completed' ? '✓' : (insights as any)?.classification_status === 'processing' ? '⟳' : '2'}
                </div>
                <span className="text-sm font-medium">AI Analysis</span>
              </div>

              {/* Step 3: Opportunity Detection */}
              <div className={`flex items-center ${(insights as any)?.opportunity_status === 'completed' ? 'text-navy-blue' : (insights as any)?.opportunity_status === 'processing' ? 'text-navy-blue' : 'text-gray'}`}>
                <div className={`w-6 h-6 rounded-full flex items-center justify-center mr-3 ${(insights as any)?.opportunity_status === 'completed' ? 'bg-navy-blue text-white' : (insights as any)?.opportunity_status === 'processing' ? 'bg-navy-blue text-white' : 'bg-gray-light'}`}>
                  {(insights as any)?.opportunity_status === 'completed' ? '✓' : (insights as any)?.opportunity_status === 'processing' ? '⟳' : '3'}
                </div>
                <span className="text-sm font-medium">Opportunity Detection</span>
              </div>
            </div>
          </div>

          <div className="mt-6 text-center">
            <p className="text-sm text-gray">This usually takes 2-5 minutes. Please be patient.</p>
          </div>
        </main>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-light">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link href="/dashboard" className="text-navy-blue hover:text-navy-blue-light text-sm">
              ← Back to Dashboard
            </Link>

            {/* PDF Download Button */}
            <button
              onClick={handleDownloadPDF}
              disabled={isDownloadingPDF}
              className="btn btn-primary text-sm flex items-center gap-2 hover:scale-105 transition-transform disabled:opacity-50 disabled:cursor-not-allowed"
            >
              {isDownloadingPDF ? (
                <>
                  <div className="spinner border-white w-4 h-4"></div>
                  Generating...
                </>
              ) : (
                <>
                  <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                  </svg>
                  Download PDF
                </>
              )}
            </button>

            {/* Share Button */}
            {(insights as any)?.share_token && (
              <button
                onClick={handleCopyShareLink}
                className="btn btn-secondary text-sm flex items-center gap-2"
              >
                {copied ? (
                  <>✓ Copied!</>
                ) : (
                  <>
                    <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                      <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
                    </svg>
                    Share Results
                  </>
                )}
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-navy-blue mb-2">Analysis Complete</h1>
          <p className="text-gray">
            <a 
              href={`https://${insights?.domain}`} 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-navy-blue hover:underline font-medium"
            >
              {insights?.domain || 'Website'}
            </a>
            {' • '}
            Analyzed on {new Date(insights?.created_at || '').toLocaleDateString()}
          </p>
        </div>

        <ExecutiveSummary
          summary={insights?.executive_summary || 'No summary available'}
          pagesCrawled={insights?.total_pages || 0}
          opportunitiesFound={insights?.total_opportunities || 0}
          domain={insights?.domain || ''}
        />

        {/* Page Inventory Table */}
        {pages.length > 0 && (
          <div className="mt-8">
            <PageInventoryTable pages={pages} />
          </div>
        )}

        {/* AI Classified Pages */}
        {(insights as any)?.classified_pages && (insights as any).classified_pages.length > 0 && (
          <div className="mt-8">
            <ClassifiedPages pages={(insights as any).classified_pages} />
          </div>
        )}

        {/* Opportunities */}
        {insights?.opportunities && insights.opportunities.length > 0 && (
          <div className="mt-8">
            <Opportunities opportunities={insights.opportunities} />
          </div>
        )}

        {/* PDF Download Button */}
        <div className="flex justify-end mt-8">
          <button
            onClick={handleDownloadPDF}
            disabled={isDownloadingPDF}
            className="btn btn-secondary text-sm flex items-center gap-2 hover:scale-105 transition-transform disabled:opacity-50 ml-auto"
          >
            {isDownloadingPDF ? (
              <>
                <div className="spinner border-navy-blue w-4 h-4"></div>
                Generating...
              </>
            ) : (
              <>
                <svg className="w-4 h-4" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 10v6m0 0l-3-3m3 3l3-3m2 8H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z" />
                </svg>
                Download PDF
              </>
            )}
          </button>
        </div>

        {/* Share Results Footer */}
        <div className="mt-12 card bg-gray-50 border-2 border-gray-light">
          <div className="flex flex-col sm:flex-row items-center justify-between gap-4">
            <div>
              <h3 className="text-lg font-semibold text-navy-blue mb-1">You Can Share These Results!</h3>
              <p className="text-sm text-gray">
                Anyone with the shared link can view this analysis without signing in
              </p>
            </div>
            <button
              onClick={handleCopyShareLink}
              className="btn btn-primary flex items-center gap-2 whitespace-nowrap hover:scale-110 transition-transform"
            >
              {copied ? (
                <>
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M5 13l4 4L19 7" />
                  </svg>
                  Link Copied!
                </>
              ) : (
                <>
                  <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                    <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M8.684 13.342C8.886 12.938 9 12.482 9 12c0-.482-.114-.938-.316-1.342m0 2.684a3 3 0 110-2.684m0 2.684l6.632 3.316m-6.632-6l6.632-3.316m0 0a3 3 0 105.367-2.684 3 3 0 00-5.367 2.684zm0 9.316a3 3 0 105.368 2.684 3 3 0 00-5.368-2.684z" />
                  </svg>
                  Copy Share Link
                </>
              )}
            </button>
          </div>
        </div>
      </main>
    </div>
  );
}