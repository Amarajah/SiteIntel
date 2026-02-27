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

  // Keep callbacks in a Ref so they don't trigger the 'connect' dependency
  const callbacksRef = useRef(callbacks);
  useEffect(() => {
    callbacksRef.current = callbacks;
  }, [callbacks]);

  const MAX_RECONNECT_ATTEMPTS = 3;
  const RECONNECT_DELAY = 3000;

  const connect = useCallback(() => {
    // Prevent multiple concurrent connection attempts
    if (!crawlId || wsRef.current?.readyState === WebSocket.CONNECTING) return;
    
    // Clean up any existing connection before starting a new one
    if (wsRef.current) {
      wsRef.current.close();
    }

    setIsConnecting(true);
    setError(null);

    try {
      const wsUrl = `${WS_URL}/ws/crawls/${crawlId}/`;
      const ws = new WebSocket(wsUrl);

      ws.onopen = () => {
        console.log('WebSocket connected');
        setIsConnecting(false);
        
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

          // Use callbacksRef.current to avoid dependency issues
          switch (message.type) {
            case 'auth_success':
              isAuthenticatedRef.current = true;
              setIsConnected(true);
              reconnectAttemptsRef.current = 0;
              callbacksRef.current.onAuthSuccess?.(message.data);
              break;

            case 'auth_failed':
              setError('Authentication failed');
              callbacksRef.current.onAuthFailed?.(message.data);
              ws.close();
              break;

            case 'crawl_started':
              callbacksRef.current.onCrawlStarted?.(message.data);
              break;

            case 'crawl_completed':
              callbacksRef.current.onCrawlCompleted?.(message.data);
              break;

            case 'classification_started':
              callbacksRef.current.onClassificationStarted?.(message.data);
              break;

            case 'classification_completed':
              callbacksRef.current.onClassificationCompleted?.(message.data);
              break;

            case 'opportunities_started':
              callbacksRef.current.onOpportunitiesStarted?.(message.data);
              break;

            case 'opportunities_completed':
              callbacksRef.current.onOpportunitiesCompleted?.(message.data);
              break;

            case 'all_complete':
              callbacksRef.current.onAllComplete?.(message.data);
              setTimeout(() => ws.close(), 1000);
              break;

            case 'ws_error':
              setError(message.data.message || 'WebSocket error');
              callbacksRef.current.onError?.(message.data);
              break;

            case 'test':
            // Heartbeat from the server, ignore/log it silently
            console.debug('Server heartbeat received');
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
        // No error state here if it's already closing to avoid loop feedback
        if (ws.readyState !== WebSocket.CLOSED) {
          setError('WebSocket connection error');
        }
        setIsConnecting(false);
      };

      ws.onclose = (event) => {
        console.log('WebSocket closed:', event.code, event.reason);
        setIsConnected(false);
        setIsConnecting(false);
        isAuthenticatedRef.current = false;
        wsRef.current = null;

        // Reconnection Logic
        if (event.code !== 1000 && reconnectAttemptsRef.current < MAX_RECONNECT_ATTEMPTS) {
          reconnectAttemptsRef.current += 1;
          reconnectTimeoutRef.current = setTimeout(() => {
            connect();
          }, RECONNECT_DELAY);
        } else if (reconnectAttemptsRef.current >= MAX_RECONNECT_ATTEMPTS) {
          setError('Failed to connect after multiple attempts.');
        }
      };

      wsRef.current = ws;
    } catch (err) {
      console.error('Failed to create WebSocket:', err);
      setError('Failed to establish WebSocket connection');
      setIsConnecting(false);
    }
  }, [crawlId]); 

  /**
   * Disconnect WebSocket
   */
  const disconnect = useCallback(() => {
    if (reconnectTimeoutRef.current) {
      clearTimeout(reconnectTimeoutRef.current);
      reconnectTimeoutRef.current = null;
    }

    if (wsRef.current) {
      // ONLY close if the state is CONNECTING or OPEN
      if (wsRef.current.readyState === WebSocket.OPEN || wsRef.current.readyState === WebSocket.CONNECTING) {
        console.log('Closing WebSocket connection intentionally...');
        wsRef.current.close(1000, 'Client disconnected');
      }
      wsRef.current = null;
    }

    setIsConnected(false);
    isAuthenticatedRef.current = false;
  }, []);

  useEffect(() => {
    connect();
    return () => disconnect();
  }, [connect, disconnect]);

  return {
    isConnected,
    isConnecting,
    lastMessage,
    error,
    disconnect,
  };
}