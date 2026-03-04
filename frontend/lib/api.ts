/**
 * API Client
 * 
 * Handles all HTTP requests to Django backend with:
 * - Automatic JWT token inclusion
 * - Token refresh on 401
 * - Error handling and parsing
 * - Type-safe responses
 */

import Cookies from 'js-cookie';
import { API_ENDPOINTS } from './config';
import type { APIError, APIResponse, CreateCrawlResponse, InsightsResponse} from '@/types/api';

// Cookie keys
const ACCESS_TOKEN_KEY = 'access_token';
const REFRESH_TOKEN_KEY = 'refresh_token';

/**
 * Get access token from cookies
 */
export function getAccessToken(): string | undefined {
  return Cookies.get(ACCESS_TOKEN_KEY);
}

/**
 * Get refresh token from cookies
 */
export function getRefreshToken(): string | undefined {
  return Cookies.get(REFRESH_TOKEN_KEY);
}

/**
 * Store tokens in cookies
 * Cookies are httpOnly in production, but we use js-cookie for dev
 */
export function setTokens(accessToken: string, refreshToken: string): void {
  // Access token expires in 1 hour (Django default)
  Cookies.set(ACCESS_TOKEN_KEY, accessToken, {
    expires: 1 / 24, // 1 hour in days
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'lax',
  });

  // Refresh token expires in 7 days (Django default)
  Cookies.set(REFRESH_TOKEN_KEY, refreshToken, {
    expires: 7,
    secure: process.env.NODE_ENV === 'production',
    sameSite: 'lax',
  });
}

/**
 * Clear all auth tokens
 */
export function clearTokens(): void {
  Cookies.remove(ACCESS_TOKEN_KEY);
  Cookies.remove(REFRESH_TOKEN_KEY);
}

/**
 * Check if user is authenticated
 */
export function isAuthenticated(): boolean {
  return !!getAccessToken();
}

/**
 * Refresh access token using refresh token
 */
async function refreshAccessToken(): Promise<string | null> {
  const refreshToken = getRefreshToken();
  
  if (!refreshToken) {
    return null;
  }

  try {
    const response = await fetch(API_ENDPOINTS.AUTH.REFRESH, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({ refresh: refreshToken }),
    });

    if (!response.ok) {
      // Refresh token is invalid or expired
      clearTokens();
      return null;
    }

    const data = await response.json();
    const newAccessToken = data.access;

    // Update access token in cookies
    Cookies.set(ACCESS_TOKEN_KEY, newAccessToken, {
      expires: 1 / 24,
      secure: process.env.NODE_ENV === 'production',
      sameSite: 'lax',
    });

    return newAccessToken;
  } catch (error) {
    console.error('Token refresh failed:', error);
    clearTokens();
    return null;
  }
}

/**
 * Make an authenticated API request
 * 
 * Automatically:
 * - Adds Authorization header with JWT
 * - Retries with refreshed token on 401
 * - Parses JSON responses
 * - Handles errors uniformly
 */
async function apiRequest<T>(
  url: string,
  options: RequestInit = {}
): Promise<APIResponse<T>> {
  const accessToken = getAccessToken();

  // Build headers
  const headers: HeadersInit = {
    'Content-Type': 'application/json',
    ...options.headers,
  };

  // Add Authorization header if token exists
  if (accessToken) {
    (headers as Record<string, string>)['Authorization'] = `Bearer ${accessToken}`;
  }

  try {
    // Make request
    const response = await fetch(url, {
      ...options,
      headers,
    });

    // Handle 401 Unauthorized - try refreshing token
    if (response.status === 401 && accessToken) {
      const newAccessToken = await refreshAccessToken();

      if (newAccessToken) {
        // Retry request with new token
        (headers as Record<string, string>)['Authorization'] = `Bearer ${accessToken}`;
        
        const retryResponse = await fetch(url, {
          ...options,
          headers,
        });

        return handleResponse<T>(retryResponse);
      } else {
        // Refresh failed - redirect to login
        if (typeof window !== 'undefined') {
          window.location.href = '/login';
        }
        
        return {
          data: undefined,
          error: { message: 'Authentication failed', status: 401 },
          status: 401,
        };
      }
    }

    return handleResponse<T>(response);
  } catch (error) {
    console.error('API request failed:', error);
    
    return {
      data: undefined,
      error: {
        message: error instanceof Error ? error.message : 'Network error',
        status: 0,
      },
      status: 0,
    };
  }
}

/**
 * Handle API response - parse JSON and extract errors
 */
async function handleResponse<T>(response: Response): Promise<APIResponse<T>> {
  const status = response.status;

  // Try to parse JSON response
  let data: any;
  try {
    const text = await response.text();
    data = text ? JSON.parse(text) : null;
  } catch (error) {
    data = null;
  }

  // Success response (2xx)
  if (response.ok) {
    return {
      data: data as T,
      error: undefined,
      status,
    };
  }

  // Error response
  const error: APIError = {
    message: data?.detail || data?.message || response.statusText,
    errors: data?.errors,
    status,
    detail: data?.detail,
  };

  return {
    data: undefined,
    error,
    status,
  };
}

/**
 * API Client Methods
 */
export const api = {
  /**
   * GET request
   */
  get: <T>(url: string, options?: RequestInit) =>
    apiRequest<T>(url, { ...options, method: 'GET' }),

  /**
   * POST request
   */
  post: <T>(url: string, body?: any, options?: RequestInit) =>
    apiRequest<T>(url, {
      ...options,
      method: 'POST',
      body: body ? JSON.stringify(body) : undefined,
    }),

  /**
   * PUT request
   */
  put: <T>(url: string, body?: any, options?: RequestInit) =>
    apiRequest<T>(url, {
      ...options,
      method: 'PUT',
      body: body ? JSON.stringify(body) : undefined,
    }),

  /**
   * PATCH request
   */
  patch: <T>(url: string, body?: any, options?: RequestInit) =>
    apiRequest<T>(url, {
      ...options,
      method: 'PATCH',
      body: body ? JSON.stringify(body) : undefined,
    }),

  /**
   * DELETE request
   */
  delete: <T>(url: string, options?: RequestInit) =>
    apiRequest<T>(url, { ...options, method: 'DELETE' }),
};

/**
 * Auth-specific API calls
 */
export const authAPI = {
  /**
   * Login user
   */
  login: async (username: string, password: string) => {
    const response = await api.post<{
      user: any;
      tokens: { access: string; refresh: string };
      message: string;
    }>(API_ENDPOINTS.AUTH.LOGIN, { username, password });

    // Store tokens on successful login
    if (response.data?.tokens) {
      setTokens(response.data.tokens.access, response.data.tokens.refresh);
    }

    return response;
  },

  /**
   * Register new user
   */
  register: async (data: {
    username: string;
    email: string;
    password: string;
    password2?: string;
    first_name?: string;
    last_name?: string;
    website?: string;
  }) => {
    return api.post(API_ENDPOINTS.AUTH.REGISTER, data);
  },

  /**
   * Logout user
   */
  logout: async () => {
    try {
      // Call logout endpoint (optional - Django may blacklist token)
      await api.post(API_ENDPOINTS.AUTH.LOGOUT);
    } finally {
      // Always clear tokens locally
      clearTokens();
    }
  },

  /**
   * Get current user info
   */
  me: async () => {
    return api.get(API_ENDPOINTS.AUTH.ME);
  },
};

/**
 * Crawls-specific API calls
 */
export const crawlsAPI = {
  /**
   * Get all crawls for authenticated user
   */
  list: async () => {
    return api.get<{
      count: number;
      next: string | null;
      previous: string | null;
      results: any[];
    }>(API_ENDPOINTS.CRAWLS.LIST);
  },

  /**
   * Get single crawl details
   */
  get: async (id: string) => {
    return api.get(API_ENDPOINTS.CRAWLS.DETAIL(id));
  },

  /**
   * Get all pages for a crawl
   */
  pages: async (id: string) => {
    return api.get(API_ENDPOINTS.CRAWLS.PAGES(id));
  },

  /**
   * Create new crawl
   */
  create: async (data: {
    domain: string;
    max_pages?: number;
    max_depth?: number;
  }) => {
    return api.post<CreateCrawlResponse>(API_ENDPOINTS.CRAWLS.CREATE, data);
  },

  /**
   * Delete crawl
   */
  delete: async (id: string) => {
    return api.delete(API_ENDPOINTS.CRAWLS.DELETE(id));
  },

  /**
   * Get crawl insights (results page data)
   */
  insights: async (id: string) => {
    return api.get<InsightsResponse>(API_ENDPOINTS.CRAWLS.INSIGHTS(id));
  },

  /**
   * Retry classification for failed crawl
   */
  retryClassification: async (id: string) => {
    return api.post(API_ENDPOINTS.CRAWLS.RETRY_CLASSIFICATION(id));
  },

  /**
   * Retry opportunity detection
   */
  retryOpportunities: async (id: string) => {
    return api.post(API_ENDPOINTS.CRAWLS.RETRY_OPPORTUNITIES(id));
  },
};