/**
 * Application Configuration
 * 
 * Centralized config for API URLs, endpoints, and app settings.
 * Uses environment variables
 */

// ============================================================================
// Environment Variables
// ============================================================================

export const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:3002';
export const WS_URL = process.env.NEXT_PUBLIC_WS_URL || 'ws://localhost:3002';
export const APP_NAME = process.env.NEXT_PUBLIC_APP_NAME || 'SiteIntel';
export const APP_URL = process.env.NEXT_PUBLIC_APP_URL || 'http://localhost:3000';

// ============================================================================
// API Endpoints
// ============================================================================

export const API_ENDPOINTS = {
  // Authentication
  AUTH: {
    LOGIN: `${API_URL}/api/auth/login/`,
    REGISTER: `${API_URL}/api/auth/register/`,
    LOGOUT: `${API_URL}/api/auth/logout/`,
    REFRESH: `${API_URL}/api/auth/token/refresh/`,
    ME: `${API_URL}/api/auth/me/`,
  },
  
  // Crawls
  CRAWLS: {
    LIST: `${API_URL}/api/crawls/`,
    CREATE: `${API_URL}/api/crawls/`,
    DETAIL: (id: string) => `${API_URL}/api/crawls/${id}/`,
    DELETE: (id: string) => `${API_URL}/api/crawls/${id}/`,
    INSIGHTS: (id: string) => `${API_URL}/api/crawls/${id}/insights/`,
    RETRY_CLASSIFICATION: (id: string) => `${API_URL}/api/crawls/${id}/retry_classification/`,
    RETRY_OPPORTUNITIES: (id: string) => `${API_URL}/api/crawls/${id}/retry_opportunities/`,
    PAGES: (id: string) => `${API_URL}/api/crawls/${id}/pages/`,
  },
  
  // WebSocket
  WS: {
    CRAWL: (id: string) => `${WS_URL}/ws/crawls/${id}/`,
  },
} as const;

// ============================================================================
// App Configuration
// ============================================================================

export const APP_CONFIG = {
  // Crawl defaults
  DEFAULT_MAX_PAGES: 20,
  DEFAULT_MAX_DEPTH: 2,
  MAX_PAGES_LIMIT: 50,
  MAX_DEPTH_OPTIONS: [1, 2],
  
  // Polling intervals (ms)
  POLLING_INTERVAL: 10000, // 10 seconds
  
  // WebSocket
  WS_RECONNECT_ATTEMPTS: 3,
  WS_RECONNECT_DELAY: 3000, // 3 seconds
  
  // Pagination
  DEFAULT_PAGE_SIZE: 20,
  
  // Date formats
  DATE_FORMAT: 'MMM dd, yyyy',
  DATETIME_FORMAT: 'MMM dd, yyyy h:mm a',
  
  // Toast duration
  TOAST_DURATION: 5000, // 5 seconds
} as const;

// ============================================================================
// Feature Flags
// ============================================================================

export const FEATURES = {
  ENABLE_REGISTRATION: true,
  ENABLE_DELETE_CRAWL: true,
  ENABLE_RECRAWL: true,
  ENABLE_CSV_EXPORT: true,
  ENABLE_PDF_EXPORT: true,
} as const;

// ============================================================================
// Status Badge Configuration
// ============================================================================

export const STATUS_CONFIG = {
  CRAWL: {
    pending: { label: 'Pending', color: 'gray' },
    crawling: { label: 'Crawling', color: 'info' },
    completed: { label: 'Completed', color: 'success' },
    failed: { label: 'Failed', color: 'danger' },
  },
  CLASSIFICATION: {
    not_started: { label: 'Not Started', color: 'gray' },
    pending: { label: 'Pending', color: 'info' },
    processing: { label: 'Processing', color: 'info' },
    completed: { label: 'Completed', color: 'success' },
    failed: { label: 'Failed', color: 'danger' },
  },
  OPPORTUNITY: {
    not_started: { label: 'Not Started', color: 'gray' },
    pending: { label: 'Pending', color: 'info' },
    processing: { label: 'Processing', color: 'info' },
    completed: { label: 'Completed', color: 'success' },
    failed: { label: 'Failed', color: 'danger' },
  },
} as const;

// ============================================================================
// Quality Band Colors
// ============================================================================

export const QUALITY_BAND_CONFIG = {
  Poor: { color: 'danger', bgClass: 'bg-danger-50', textClass: 'text-danger-700' },
  'Needs Work': { color: 'warning', bgClass: 'bg-warning-50', textClass: 'text-warning-700' },
  Good: { color: 'info', bgClass: 'bg-info-50', textClass: 'text-info-700' },
  Excellent: { color: 'success', bgClass: 'bg-success-50', textClass: 'text-success-700' },
} as const;

// ============================================================================
// Impact/Effort Colors
// ============================================================================

export const IMPACT_CONFIG = {
  high: { label: 'High Impact', color: 'danger', icon: '🔴' },
  medium: { label: 'Medium Impact', color: 'warning', icon: '🟡' },
  low: { label: 'Low Impact', color: 'success', icon: '🟢' },
} as const;

export const EFFORT_CONFIG = {
  low: { label: 'Low Effort', color: 'success' },
  medium: { label: 'Medium Effort', color: 'warning' },
  high: { label: 'High Effort', color: 'danger' },
} as const;