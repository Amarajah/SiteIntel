/**
 * usePolling Hook
 * 
 * Polls API endpoint at regular intervals.
 * Used as fallback when WebSocket fails.
 * 
 * Usage:
 * const { data, isPolling, error } = usePolling(
 *   () => crawlsAPI.insights(crawlId),
 *   10000, // Poll every 10 seconds
 *   shouldPoll // Boolean to enable/disable
 * );
 */

import { useEffect, useState, useCallback, useRef } from 'react';

interface UsePollingOptions<T> {
  interval?: number; // Polling interval in ms (default: 10000)
  enabled?: boolean; // Whether polling is enabled (default: true)
  onSuccess?: (data: T) => void;
  onError?: (error: any) => void;
}

interface UsePollingReturn<T> {
  data: T | null;
  isPolling: boolean;
  error: string | null;
  refetch: () => Promise<void>;
}

export default function usePolling<T>(
  fetcher: () => Promise<{ data?: T; error?: any; status: number }>,
  options: UsePollingOptions<T> = {}
): UsePollingReturn<T> {
  const {
    interval = 10000,
    enabled = true,
  } = options;

  const [data, setData] = useState<T | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const intervalRef = useRef<NodeJS.Timeout | null>(null);
  const isMountedRef = useRef(true);
  
  // Store fetcher and options in Refs to prevent interval restarts
  const fetcherRef = useRef(fetcher);
  const optionsRef = useRef(options);

  useEffect(() => {
    fetcherRef.current = fetcher;
    optionsRef.current = options;
  }, [fetcher, options]);

  /**
   * Fetch data once
   */
  const refetch = useCallback(async () => {
    // Check enabled status from the actual prop to react to changes
    if (!enabled) return;

    setIsPolling(true);
    setError(null);

    try {
      const response = await fetcherRef.current();

      if (!isMountedRef.current) return;

      if (response.data) {
        setData(response.data);
        optionsRef.current.onSuccess?.(response.data);
      } else {
        const errorMsg = response.error?.message || 'Failed to fetch data';
        setError(errorMsg);
        optionsRef.current.onError?.(response.error);
      }
    } catch (err) {
      if (!isMountedRef.current) return;
      
      const errorMsg = err instanceof Error ? err.message : 'An error occurred';
      setError(errorMsg);
      optionsRef.current.onError?.(err);
    } finally {
      if (isMountedRef.current) {
        setIsPolling(false);
      }
    }
  }, [enabled]); // Only depend on 'enabled'

  /**
   * Start/Stop polling interval
   */
  useEffect(() => {
    if (!enabled) {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
      return;
    }

    // Initial fetch
    refetch();

    // Setup interval
    intervalRef.current = setInterval(refetch, interval);

    return () => {
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
    };
  }, [enabled, interval, refetch]);

  // Track mounted state
  useEffect(() => {
    isMountedRef.current = true;
    return () => {
      isMountedRef.current = false;
    };
  }, []);

  return {
    data,
    isPolling,
    error,
    refetch,
  };
}