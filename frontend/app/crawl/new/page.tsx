'use client';

/**
 * New Crawl Form Page
 * 
 * Form to start a new website crawl with:
 * - Domain URL input (required, validated)
 * - Max pages input (1-50, default 20)
 * - Max depth dropdown (1 or 2, default 2)
 * - Tooltips for help
 * - Pre-fill domain from query param (re-crawl)
 */

import { useState, useEffect } from 'react';
import { useRouter, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import ProtectedRoute from '@/components/layout/ProtectedRoute';
import { crawlsAPI } from '@/lib/api';


export default function NewCrawlPage() {
  return (
    <ProtectedRoute>
      <NewCrawlForm />
    </ProtectedRoute>
  );
}

function NewCrawlForm() {
  const router = useRouter();
  const searchParams = useSearchParams();
  
  // Pre-fill domain from query param (for re-crawl)
  const prefillDomain = searchParams.get('domain') || '';

  const [formData, setFormData] = useState({
    domain: prefillDomain,
    max_pages: 50,
    max_depth: 2,
  });

  const [error, setError] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [showTooltip, setShowTooltip] = useState<string | null>(null);

  // Update domain if query param changes
  useEffect(() => {
    if (prefillDomain) {
      setFormData(prev => ({ ...prev, domain: prefillDomain }));
    }
  }, [prefillDomain]);

  const handleChange = (e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>) => {
  const { name, value } = e.target;
  setFormData(prev => ({
    ...prev,
    [name]: name === 'max_pages' || name === 'max_depth' 
      ? (value === '' ? 0 : parseInt(value, 10))  // Handle empty string
      : value,
  }));
};

  const validateForm = (): string | null => {
    // Domain is required
    if (!formData.domain.trim()) {
      return 'Domain URL is required';
    }

    // Basic URL validation
    let url = formData.domain.trim();
    
    // Add https:// if no protocol
    if (!url.startsWith('http://') && !url.startsWith('https://')) {
      url = 'https://' + url;
      setFormData(prev => ({ ...prev, domain: url }));
    }

    // Validate URL format
    try {
      new URL(url);
    } catch {
      return 'Please enter a valid URL (e.g., example.com or https://example.com)';
    }

    // Max pages validation
    if (formData.max_pages < 1 || formData.max_pages > 200) {
      return 'Max pages must be between 1 and 200';
    }

    // Max depth validation
    if (![1, 2].includes(formData.max_depth)) {
      return 'Max depth must be 1 or 2';
    }

    return null;
  };

  // Function to parse error messages and provide user-friendly feedback
  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    // Validate form first
    const validationError = validateForm();
    if (validationError) {
      setError(validationError);
      return;
    }

    setIsSubmitting(true);
    setError('');

    try {
      const response = await crawlsAPI.create({
        domain: formData.domain.trim(),
        max_pages: formData.max_pages,
        max_depth: formData.max_depth,
      });

      if (response.data) {
        router.push(`/results/${response.data.id}`);
      } else {
        // Parse domain lock error to show minutes
        let errorMessage = response.error?.message || 'Failed to start crawl';
        
        // Check if it's a domain lock error with time format
        const timeMatch = errorMessage.match(/(\d+):(\d+):(\d+)/);
        if (timeMatch) {
          const hours = parseInt(timeMatch[1]);
          const minutes = parseInt(timeMatch[2]);
          const totalMinutes = hours * 60 + minutes;
          errorMessage = `Domain was recently crawled. Please wait ${totalMinutes} more minutes before re-crawling.`;
        }
        
        setError(errorMessage);
      }
    } catch (err: any) {
      let errorMessage = err.response?.data?.message || 'An unexpected error occurred';
      
      // Parse time format in catch block too
      const timeMatch = errorMessage.match(/(\d+):(\d+):(\d+)/);
      if (timeMatch) {
        const hours = parseInt(timeMatch[1]);
        const minutes = parseInt(timeMatch[2]);
        const totalMinutes = hours * 60 + minutes;
        errorMessage = `Domain was recently crawled. Please wait ${totalMinutes} more minutes before re-crawling.`;
      }
      
      setError(errorMessage);
    } finally {
      setIsSubmitting(false);
    }
  };


  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white border-b border-gray-light">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between h-16">
            <Link href="/dashboard" className="flex items-center text-navy-blue hover:text-navy-blue-light">
              <svg className="w-5 h-5 mr-2" fill="none" stroke="currentColor" viewBox="0 0 24 24">
                <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M15 19l-7-7 7-7" />
              </svg>
              Back to Dashboard
            </Link>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="max-w-3xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        {/* Page Header */}
        <div className="text-center mb-8">
          <h1 className="text-3xl font-bold text-navy-blue mb-2">Start New Crawl</h1>
          <p className="text-gray">
            Enter a website URL to begin comprehensive SEO analysis
          </p>
        </div>

        {/* Form Card */}
        <div className="card">
          <form onSubmit={handleSubmit} className="space-y-6">
            {/* Error Alert */}
            {error && (
              <div className="alert alert-danger">
                {error}
              </div>
            )}

            {/* Domain URL Field */}
            <div>
              <label htmlFor="domain" className="flex items-center text-sm font-medium text-navy-blue mb-2">
                Domain URL *
                <button
                  type="button"
                  onMouseEnter={() => setShowTooltip('domain')}
                  onMouseLeave={() => setShowTooltip(null)}
                  className="ml-2 text-gray hover:text-navy-blue"
                >
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
                  </svg>
                </button>
              </label>
              {showTooltip === 'domain' && (
                <div className="mb-2 text-xs text-gray bg-gray-light p-2 rounded">
                  Enter the full website URL (e.g., example.com or https://example.com)
                </div>
              )}
              <input
                id="domain"
                type="text"
                name="domain"
                value={formData.domain}
                onChange={handleChange}
                className="input"
                placeholder="example.com or https://example.com"
                disabled={isSubmitting}
                autoFocus
              />
            </div>

            {/* Max Pages Field */}
            <div>
              <label htmlFor="max_pages" className="flex items-center text-sm font-medium text-navy-blue mb-2">
                Maximum Pages
                <button
                  type="button"
                  onMouseEnter={() => setShowTooltip('max_pages')}
                  onMouseLeave={() => setShowTooltip(null)}
                  className="ml-2 text-gray hover:text-navy-blue"
                >
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
                  </svg>
                </button>
              </label>
              {showTooltip === 'max_pages' && (
                <div className="mb-2 text-xs text-gray bg-gray-light p-2 rounded">
                  Maximum number of pages to crawl (1-200). Higher numbers take longer but provide more comprehensive analysis.
                </div>
              )}
              <input
                id="max_pages"
                type="number"
                name="max_pages"
                value={formData.max_pages}
                onChange={handleChange}
                min={1}
                max={200}
                className="input"
                disabled={isSubmitting}
              />
              <p className="mt-1 text-xs text-gray">
                Current: {formData.max_pages} pages (Range: 1-200, Default: 50)
              </p>
            </div>

            {/* Max Depth Field */}
            <div>
              <label htmlFor="max_depth" className="flex items-center text-sm font-medium text-navy-blue mb-2">
                Crawl Depth
                <button
                  type="button"
                  onMouseEnter={() => setShowTooltip('max_depth')}
                  onMouseLeave={() => setShowTooltip(null)}
                  className="ml-2 text-gray hover:text-navy-blue"
                >
                  <svg className="w-4 h-4" fill="currentColor" viewBox="0 0 20 20">
                    <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
                  </svg>
                </button>
              </label>
              {showTooltip === 'max_depth' && (
                <div className="mb-2 text-xs text-gray bg-gray-light p-2 rounded">
                  <strong>Depth 1:</strong> Homepage + pages directly linked from homepage<br />
                  <strong>Depth 2:</strong> Includes pages linked from those pages (recommended)
                </div>
              )}
              <select
                id="max_depth"
                name="max_depth"
                value={formData.max_depth}
                onChange={handleChange}
                className="input"
                disabled={isSubmitting}
              >
                <option value={1}>Depth 1 - Homepage + Direct Links</option>
                <option value={2}>Depth 2 - Homepage + 2 Levels Deep (Recommended)</option>
              </select>
            </div>

            {/* Info Box */}
            <div className="bg-info-light border border-info p-4 rounded-lg">
              <div className="flex">
                <svg className="w-5 h-5 text-info mr-3 shrink-0" fill="currentColor" viewBox="0 0 20 20">
                  <path fillRule="evenodd" d="M18 10a8 8 0 11-16 0 8 8 0 0116 0zm-7-4a1 1 0 11-2 0 1 1 0 012 0zM9 9a1 1 0 000 2v3a1 1 0 001 1h1a1 1 0 100-2v-3a1 1 0 00-1-1H9z" clipRule="evenodd" />
                </svg>
                <div className="text-sm text-navy-blue">
                  <p className="font-medium mb-1">What happens next?</p>
                  <ul className="list-disc list-inside space-y-1 text-gray">
                    <li>We'll crawl up to {formData.max_pages} pages from your website</li>
                    <li>AI will analyze 5 pages for detailed insights</li>
                    <li>You'll get opportunity recommendations and an executive summary</li>
                    <li>Results typically take 2-5 minutes depending on website size</li>
                  </ul>
                </div>
              </div>
            </div>

            {/* Submit Button */}
            <div className="flex items-center justify-between pt-4">
              <Link href="/dashboard" className="text-sm text-gray hover:text-navy-blue">
                Cancel
              </Link>
              <button
                type="submit"
                disabled={isSubmitting}
                className="btn btn-primary"
              >
                {isSubmitting ? (
                  <>
                    <span className="spinner mr-2"></span>
                    Starting Crawl...
                  </>
                ) : (
                  'Start Crawl & Analyze'
                )}
              </button>
            </div>
          </form>
        </div>

        {/* Help Text */}
        <p className="mt-6 text-center text-xs text-gray">
          By starting a crawl, you agree that this tool will access publicly available pages on the specified website
        </p>
      </main>
    </div>
  );
}