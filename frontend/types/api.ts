/**
 * API Type Definitions
 * 
 * These types match the backend Django API responses exactly.
 * In sync with backend/django/crawl/models.py
 */

// ============================================================================
// Authentication Types
// ============================================================================

export interface User {
  id: string;
  username: string;
  email: string;
  first_name: string;
  last_name: string;
  date_joined: string;
}

export interface LoginResponse {
  user: User;
  tokens: {
    access: string;
    refresh: string;
  };
  message: string;
}

export interface RegisterRequest {
  username: string;
  email: string;
  password: string;
  first_name?: string;
  last_name?: string;
}

// ============================================================================
// Crawl Session Types
// ============================================================================

export type CrawlStatus = 'pending' | 'crawling' | 'completed' | 'failed';
export type ClassificationStatus = 'not_started' | 'pending' | 'processing' | 'completed' | 'failed';
export type OpportunityStatus = 'not_started' | 'pending' | 'processing' | 'completed' | 'failed';

export interface CrawlSession {
  id: string;
  domain: string;
  status: CrawlStatus;
  pages_crawled: number;
  pages_failed: number;
  max_pages: number;
  max_depth: number;
  classification_status: ClassificationStatus;
  opportunity_status: OpportunityStatus;
  opportunities: Opportunity[];
  executive_summary: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  failed_at: string | null;
  created_by: string;
}

export interface CreateCrawlRequest {
  domain: string;
  max_pages?: number;
  max_depth?: number;
}

export interface CreateCrawlResponse {
  id: string;
  domain: string;
  status: CrawlStatus;
  max_pages: number;
  max_depth: number;
  created_at: string;
  message: string;
}

export interface CrawlListResponse {
  count: number;
  next: string | null;
  previous: string | null;
  results: CrawlSession[];
}

// ============================================================================
// Page Types
// ============================================================================

export type ContentDepth = 'thin' | 'moderate' | 'substantial';
export type PageIntent = 'informational' | 'transactional' | 'navigational';
export type ContentType = 'blog_post' | 'product_page' | 'landing_page' | 'about' | 'other';
export type QualityBand = 'Poor' | 'Needs Work' | 'Good' | 'Excellent';

export interface Page {
  id: string;
  url: string;
  title: string | null;
  meta_description: string | null;
  status_code: number;
  word_count: number | null;
  sentence_count: number | null;
  readability_score: number | null;
  h1_count: number | null;
  h2_count: number | null;
  image_count: number | null;
  images_without_alt: number | null;
  response_time_ms: number | null;
  crawl_depth: number;
  is_duplicate_title: boolean;
  is_duplicate_description: boolean;
  meta_description_length: number | null;
  title_length: number | null;
  crawled_at: string;
  
  // AI Classification fields (only present on classified pages)
  ai_content_type: ContentType | null;
  content_depth: ContentDepth | null;
  page_intent: PageIntent | null;
  quality_score: number | null;
  quality_band: QualityBand | null;
  seo_issues: string[] | null;
  seo_issues_list: string[] | null;
  ai_summary: string | null;
  classified_at: string | null;
  classification_model: string | null;
}

// ============================================================================
// Insights Types (Results Page Data)
// ============================================================================

export interface InsightsResponse {
  status?: string;
  domain: string;
  created_at: string;
  total_pages: number;
  // Classification data
  classification_status: ClassificationStatus;
  classification_message: string | null;
  classified_pages: Page[];
  total_classified: number;
  retry_available: boolean;
  
  // Opportunity detection data
  opportunity_status: OpportunityStatus;
  opportunity_message: string;
  opportunities: Opportunity[];
  total_opportunities: number;
  executive_summary: string;
  retry_opportunities_available: boolean;
}

// ============================================================================
// Opportunity Types
// ============================================================================

export type ImpactLevel = 'high' | 'medium' | 'low';
export type EffortLevel = 'low' | 'medium' | 'high';

export interface Opportunity {
  id: string;
  title: string;
  impact: ImpactLevel;
  effort: EffortLevel;
  affected_pages: number;
  total_pages: number;
  percentage: number;
  recommendation: string;
  rank: number;
}

// ============================================================================
// WebSocket Event Types
// ============================================================================

export type WebSocketEventType = 
  | 'auth'
  | 'auth_success'
  | 'auth_failed'
  | 'crawl_started'
  | 'crawl_completed'
  | 'classification_started'
  | 'classification_completed'
  | 'opportunities_started'
  | 'opportunities_completed'
  | 'all_complete'
  | 'ws_error'
  | 'test';

export interface WebSocketMessage {
  type: WebSocketEventType;
  data: {
    message?: string;
    domain?: string;
    pages_crawled?: number;
    pages_failed?: number;
    pages_classified?: number;
    opportunities_found?: number;
    executive_summary?: string;
    crawl_id?: string;
    user?: string;
    [key: string]: any;
  };
}

export interface WebSocketAuthMessage {
  type: 'auth';
  token: string;
}

// ============================================================================
// API Error Types
// ============================================================================

export interface APIError {
  detail?: string;
  message?: string;
  errors?: Record<string, string[]>;
  status?: number;
}

// ============================================================================
// Utility Types
// ============================================================================

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface APIResponse<T> {
  data?: T;
  error?: APIError;
  status: number;
}