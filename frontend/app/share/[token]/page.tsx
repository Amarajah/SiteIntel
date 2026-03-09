'use client';

/**
 * Public Share Page
 * Displays crawl results publicly without authentication
 * Accessible via /share/{token}
 */

import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import ExecutiveSummary from '@/components/results/ExecutiveSummary';
import PageInventoryTable from '@/components/results/PageInventoryTable';
import ClassifiedPages from '@/components/results/ClassifiedPages';
import Opportunities from '@/components/results/Opportunities';

export default function PublicSharePage() {
  const params = useParams();
  const token = params.token as string;

  const [data, setData] = useState<any>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [isDownloadingPDF, setIsDownloadingPDF] = useState(false);

  useEffect(() => {
    const fetchPublicCrawl = async () => {
      try {
        const response = await fetch(`http://localhost:3002/api/crawls/share/${token}/`);
        
        if (!response.ok) {
          throw new Error('Shared crawl not found');
        }

        const result = await response.json();
        setData(result);
      } catch (err: any) {
        setError(err.message || 'Failed to load shared results');
      } finally {
        setIsLoading(false);
      }
    };

    fetchPublicCrawl();
  }, [token]);

  const handleDownloadPDF = async () => {
  setIsDownloadingPDF(true);
  try {
    const response = await fetch(`http://localhost:3002/api/crawls/share/${token}/export-pdf/`);

    if (!response.ok) {
      alert('Failed to generate PDF');
      return;
    }

    const blob = await response.blob();
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `siteintel-report-${data?.crawl?.domain}-${new Date().toISOString().split('T')[0]}.pdf`;
    document.body.appendChild(a);
    a.click();
    window.URL.revokeObjectURL(url);
    document.body.removeChild(a);
  } catch (error) {
    console.error('PDF download failed:', error);
    alert('Failed to download PDF');
  } finally {
    setIsDownloadingPDF(false);
  }
};

  if (isLoading) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50">
        <div className="text-center">
          <div className="spinner border-navy-blue w-8 h-8 mb-4 mx-auto"></div>
          <p className="text-gray">Loading shared results...</p>
        </div>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-gray-50 px-4">
        <div className="card max-w-md w-full text-center">
          <div className="text-red-600 mb-4">
            <svg className="w-12 h-12 mx-auto" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M12 8v4m0 4h.01M21 12a9 9 0 11-18 0 9 9 0 0118 0z" />
            </svg>
          </div>
          <h3 className="text-lg font-semibold text-navy-blue mb-2">Shared Crawl Not Found!</h3>
          <p className="text-gray mb-6">{error}!</p>
          <Link href="/" className="btn btn-primary text-sm">Go to Homepage</Link>
        </div>
      </div>
    );
  }

  const { crawl, insights, pages } = data;

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-light">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center gap-2">
              <div className="w-8 h-8 bg-navy-blue rounded-lg flex items-center justify-center text-white font-bold">
                S
              </div>
              <span className="font-semibold text-navy-blue">SiteIntel</span>
            </div>
            {/* PDF Download Button */}
          <button
            onClick={handleDownloadPDF}
            disabled={isDownloadingPDF}
            className="btn btn-secondary text-sm flex items-center gap-2 hover:scale-105 transition-transform disabled:opacity-50"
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
            <span className="text-sm text-gray">Shared Results</span>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        <div className="mb-8">
          <h1 className="text-3xl font-bold text-navy-blue mb-2">Analysis Results</h1>
          <p className="text-gray">
            <a 
              href={`https://${crawl.domain}`} 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-navy-blue hover:underline font-medium"
            >
              {crawl.domain}
            </a>
            {' • '}
            Analyzed on {new Date(crawl.created_at).toLocaleDateString()}
          </p>
        </div>

        <ExecutiveSummary
          summary={insights?.executive_summary || 'No summary available'}
          pagesCrawled={crawl.pages_crawled || 0}
          opportunitiesFound={insights?.total_opportunities || 0}
          domain={crawl.domain}
        />

        {/* Page Inventory Table */}
        {pages && pages.length > 0 && (
          <div className="mt-8">
            <PageInventoryTable pages={pages} />
          </div>
        )}

        {/* AI Classified Pages */}
        {insights?.classified_pages && insights.classified_pages.length > 0 && (
          <div className="mt-8">
            <ClassifiedPages pages={insights.classified_pages} />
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

        {/* CTA for Visitors */}
        <div className="mt-12 card bg-navy-blue text-white text-center">
          <h2 className="text-2xl font-bold mb-4">Would You Like To Run Your Own SEO Analysis?</h2>
          <p className="text-navy-blue-dark text-opacity-90 mb-6">
            Create a free SiteIntel account or login to analyze your own websites and get AI-powered SEO recommendations.
          </p>
          <div className="flex gap-4 justify-center">
            <Link href="/register" className="btn bg-navy-blue text-white hover:bg-navy-blue-dark hover:scale-105 transition-all duration-200">
              Create Free Account
            </Link>
            <Link href="/login" className="btn bg-navy-blue text-white hover:bg-navy-blue-dark hover:scale-105 transition-all duration-200">
              Sign In
            </Link>
          </div>
        </div>
      </main>
    </div>
  );
}