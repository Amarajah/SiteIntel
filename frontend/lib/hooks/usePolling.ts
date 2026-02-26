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
    onSuccess,
    onError,
  } = options;

  const [data, setData] = useState<T | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const intervalRef = useRef<NodeJS.Timeout | null>(null);
  const isMountedRef = useRef(true);

  /**
   * Fetch data once
   */
  const refetch = useCallback(async () => {
    if (!enabled) return;

    setIsPolling(true);
    setError(null);

    try {
      const response = await fetcher();

      if (!isMountedRef.current) return;

      if (response.data) {
        setData(response.data);
        onSuccess?.(response.data);
      } else {
        const errorMsg = response.error?.message || 'Failed to fetch data';
        setError(errorMsg);
        onError?.(response.error);
      }
    } catch (err) {
      if (!isMountedRef.current) return;
      
      const errorMsg = err instanceof Error ? err.message : 'An error occurred';
      setError(errorMsg);
      onError?.(err);
    } finally {
      if (isMountedRef.current) {
        setIsPolling(false);
      }
    }
  }, [fetcher, enabled, onSuccess, onError]);

  /**
   * Start polling
   */
  useEffect(() => {
    if (!enabled) {
      // Clear interval if polling is disabled
      if (intervalRef.current) {
        clearInterval(intervalRef.current);
        intervalRef.current = null;
      }
      return;
    }

    // Fetch immediately on mount/enable
    refetch();

    // Set up interval
    intervalRef.current = setInterval(() => {
      refetch();
    }, interval);

    // Cleanup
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