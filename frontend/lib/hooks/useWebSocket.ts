/**
 * useWebSocket Hook
 * 
 * Manages WebSocket connection for live crawl updates.
 * 
 * Features:
 * - Auto-connect and authenticate
 * - Event listening with callbacks
 * - Auto-reconnect on disconnect (3 attempts)
 * - Clean disconnect on unmount
 * 
 * Usage:
 * const { isConnected, lastMessage } = useWebSocket(crawlId, {
 *   onCrawlStarted: (data) => console.log('Crawl started', data),
 *   onCrawlCompleted: (data) => console.log('Crawl completed', data),
 * });
 */

import { useEffect, useRef, useState, useCallback } from 'react';
import { getAccessToken } from '../api';
import { WS_URL } from '../config';
import type { WebSocketMessage } from '@/types/api';

interface WebSocketCallbacks {
  onAuthSuccess?: (data: any) => void;
  onAuthFailed?: (data: any) => void;
  onCrawlStarted?: (data: any) => void;
  onCrawlCompleted?: (data: any) => void;
  onClassificationStarted?: (data: any) => void;
  onClassificationCompleted?: (data: any) => void;
  onOpportunitiesStarted?: (data: any) => void;
  onOpportunitiesCompleted?: (data: any) => void;
  onAllComplete?: (data: any) => void;
  onError?: (data: any) => void;
}

interface UseWebSocketReturn {
  isConnected: boolean;
  isConnecting: boolean;
  lastMessage: WebSocketMessage | null;
  error: string | null;
  disconnect: () => void;
}

export default function useWebSocket(
  crawlId: string,
  callbacks: WebSocketCallbacks = {}
): UseWebSocketReturn {
  const [isConnected, setIsConnected] = useState(false);
  const [isConnecting, setIsConnecting] = useState(false);
  const [lastMessage, setLastMessage] = useState<WebSocketMessage | null>(null);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const reconnectAttemptsRef = useRef(0);
  const reconnectTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const isAuthenticatedRef = useRef(false);

  const MAX_RECONNECT_ATTEMPTS = 3;
  const RECONNECT_DELAY = 3000; // 3 seconds

  /**
   * Connect to WebSocket
   */
  const connect = useCallback(() => {
    if (!crawlId) return;

    setIsConnecting(true);
    setError(null);

    try {
      const wsUrl = `${WS_URL}/ws/crawls/${crawlId}/`;
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        console.log('WebSocket connected');
        setIsConnecting(false);
        
        // Send authentication
        const token = getAccessToken();
        if (token) {
          ws.send(JSON.stringify({ type: 'auth', token }));
        } else {
          setError('No authentication token available');
          ws.close();
        }
      };

      ws.onmessage = (event) => {
        try {
          const message: WebSocketMessage = JSON.parse(event.data);
          setLastMessage(message);

          // Handle message by type
          switch (message.type) {
            case 'auth_success':
              isAuthenticatedRef.current = true;
              setIsConnected(true);
              reconnectAttemptsRef.current = 0; // Reset on successful auth
              callbacks.onAuthSuccess?.(message.data);
              break;

            case 'auth_failed':
              setError('Authentication failed');
              callbacks.onAuthFailed?.(message.data);
              ws.close();
              break;

            case 'crawl_started':
              callbacks.onCrawlStarted?.(message.data);
              break;

            case 'crawl_completed':
              callbacks.onCrawlCompleted?.(message.data);
              break;

            case 'classification_started':
              callbacks.onClassificationStarted?.(message.data);
              break;

            case 'classification_completed':
              callbacks.onClassificationCompleted?.(message.data);
              break;

            case 'opportunities_started':
              callbacks.onOpportunitiesStarted?.(message.data);
              break;

            case 'opportunities_completed':
              callbacks.onOpportunitiesCompleted?.(message.data);
              break;

            case 'all_complete':
              callbacks.onAllComplete?.(message.data);
              // Close connection after completion
              setTimeout(() => ws.close(), 1000);
              break;

            case 'ws_error':
              setError(message.data.message || 'WebSocket error');
              callbacks.onError?.(message.data);
              break;

            default:
              console.log('Unknown WebSocket message type:', message.type);
          }
        } catch (err) {
          console.error('Failed to parse WebSocket message:', err);
        }
      };

      ws.onerror = (event) => {
        console.error('WebSocket error:', event);
        setError('WebSocket connection error');
        setIsConnecting(false);
      };

      ws.onclose = (event) => {
        console.log('WebSocket closed:', event.code, event.reason);
        setIsConnected(false);
        setIsConnecting(false);
        isAuthenticatedRef.current = false;

        // Attempt reconnection if not intentional close
        if (event.code !== 1000 && reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
          reconnectAttemptsRef.current += 1;
          console.log(`Reconnecting... Attempt ${reconnectAttemptsRef.current}/${MAX_RECONNECT_ATTEMPTS}`);
          
          reconnectTimeoutRef.current = setTimeout(() => {
            connect();
          }, RECONNECT_DELAY);
        } else if (reconnectAttemptsRef.current >= MAX_RECONNECT_ATTEMPTS) {
          setError('Failed to connect after multiple attempts. Using polling fallback.');
        }
      };

      wsRef.current = ws;
    } catch (err) {
      console.error('Failed to create WebSocket:', err);
      setError('Failed to establish WebSocket connection');
      setIsConnecting(false);
    }
  }, [crawlId, callbacks]);

  /**
   * Disconnect WebSocket
   */
  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
    }

    if (wsRef.current) {
      wsRef.current.close(1000, 'Client disconnected');
      wsRef.current = null;
    }

    setIsConnected(false);
    isAuthenticatedRef.current = false;
  }, []);

  // Connect on mount
  useEffect(() => {
    connect();

    // Cleanup on unmount
    return () => {
      disconnect();
    };
  }, [connect, disconnect]);

  return {
    isConnected,
    isConnecting,
    lastMessage,
    error,
    disconnect,
  };
}