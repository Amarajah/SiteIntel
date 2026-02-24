'use client';

/**
 * Dashboard Page
 * 
 * Main landing page after login showing:
 * - List of all user's crawls
 * - "New Crawl" button
 * - Empty state for new users
 * - Loading state while fetching
 */

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import ProtectedRoute from '@/components/layout/ProtectedRoute';
import CrawlCard from '@/components/crawls/CrawlCard';
import { useAuth } from '@/lib/contexts/AuthContext';
import { crawlsAPI } from '@/lib/api';
import type { CrawlSession } from '@/types/api';

export default function DashboardPage() {
  return (
    <ProtectedRoute>
      <DashboardContent />
    </ProtectedRoute>
  );
}

function DashboardContent() {
  const router = useRouter();
  const { user, logout } = useAuth();
  
  const [crawls, setCrawls] = useState<CrawlSession[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');

  // Fetch crawls on mount
  useEffect(() => {
    fetchCrawls();
  }, []);

  const fetchCrawls = async () => {
    setIsLoading(true);
    setError('');

    try {
      const response = await crawlsAPI.list();

      if (response.data) {
        setCrawls(response.data.results);
      } else {
        setError(response.error?.message || 'Failed to load crawls');
      }
    } catch (err) {
      setError('An unexpected error occurred');
    } finally {
      setIsLoading(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      const response = await crawlsAPI.delete(id);

      if (response.status === 204 || response.status === 200) {
        // Remove from list
        setCrawls((prev) => prev.filter((crawl) => crawl.id !== id));
      } else {
        alert('Failed to delete crawl');
      }
    } catch (err) {
      alert('Failed to delete crawl');
    }
  };

  const handleRecrawl = (domain: string) => {
    // Redirect to new crawl form with pre-filled domain
    router.push(`/crawl/new?domain=${encodeURIComponent(domain)}`);
  };

  const handleRetry = async (id: string) => {
    try {
      const response = await crawlsAPI.retryClassification(id);

      if (response.data) {
        // Refresh crawls list
        fetchCrawls();
      } else {
        alert('Failed to retry crawl');
      }
    } catch (err) {
      alert('Failed to retry crawl');
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-light">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <div className="flex items-center">
              <h1 className="text-5xl font-black tracking-tight text-navy-blue">SiteIntel</h1>
            </div>
            <div className="flex items-center gap-4">
              <span className="text-base text-gray">
                Welcome, {user?.username || 'User'}
              </span>
              <button
                onClick={logout}
                className="px-6 py-3 bg-navy-blue text-white font-semibold rounded-full hover:bg-opacity-90 hover:scale-110 transition-all duration-200 shadow-md hover:shadow-lg"
                >
                Logout
            </button>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8">
        {/* Page Header */}
        <div className="flex items-center justify-between mb-8">
          <div>
            <h2 className="text-3xl font-bold text-navy-blue mb-2">My Crawls</h2>
            <p className="text-gray">
              View all your domain analysis reports
            </p>
          </div>
          <Link 
            href="/crawl/new" 
            className="px-6 py-3 bg-navy-blue text-white font-semibold rounded-full hover:bg-opacity-90 hover:scale-110 transition-all duration-200 shadow-md hover:shadow-lg"
            >
            + New Crawl
            </Link>
        </div>

        {/* Error Alert */}
        {error && (
          <div className="mb-6 alert alert-danger">
            {error}
            <button
              onClick={fetchCrawls}
              className="ml-4 px-4 py-2 underline font-medium"
            >
              Retry
            </button>
          </div>
        )}

        {/* Loading State */}
        {isLoading && (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((i) => (
              <div key={i} className="card animate-pulse">
                <div className="h-6 bg-gray-light rounded w-3/4 mb-4"></div>
                <div className="h-4 bg-gray-light rounded w-1/2 mb-6"></div>
                <div className="grid grid-cols-2 gap-4">
                  <div className="h-12 bg-gray-light rounded"></div>
                  <div className="h-12 bg-gray-light rounded"></div>
                </div>
              </div>
            ))}
          </div>
        )}

        {/* Empty State */}
        {!isLoading && !error && crawls.length === 0 && (
          <div className="text-center py-12">
            <div className="inline-flex items-center justify-center w-16 h-16 bg-gray-light rounded-full mb-4">
              <svg
                className="w-8 h-8 text-gray"
                fill="none"
                stroke="currentColor"
                viewBox="0 0 24 24"
              >
                <path
                  strokeLinecap="round"
                  strokeLinejoin="round"
                  strokeWidth={2}
                  d="M9 12h6m-6 4h6m2 5H7a2 2 0 01-2-2V5a2 2 0 012-2h5.586a1 1 0 01.707.293l5.414 5.414a1 1 0 01.293.707V19a2 2 0 01-2 2z"
                />
              </svg>
            </div>
            <h3 className="text-xl font-semibold text-navy-blue mb-2">
              No crawls yet
            </h3>
            <p className="text-gray mb-6">
              Start your first website analysis to see results here
            </p>
            <Link href="/crawl/new" className="btn btn-primary">
              Create Your First Crawl
            </Link>
          </div>
        )}

        {/* Crawls Grid */}
        {!isLoading && !error && crawls.length > 0 && (
          <div className="grid gap-6 md:grid-cols-2 lg:grid-cols-3">
            {crawls.map((crawl) => (
              <CrawlCard
                key={crawl.id}
                crawl={crawl}
                onDelete={handleDelete}
                onRecrawl={handleRecrawl}
                onRetry={handleRetry}
              />
            ))}
          </div>
        )}
      </main>
    </div>
  );
}