'use client';

/**
 * Authentication Context
 * 
 * Provides authentication state and methods to entire app.
 * Use the useAuth() hook in components to access:
 * - user: Current user object or null
 * - login: Login function
 * - logout: Logout function
 * - register: Register function
 * - isLoading: Loading state during auth check
 */

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { useRouter } from 'next/navigation';
import { authAPI, isAuthenticated, clearTokens } from '../api';
import type { User } from '@/types/api';

interface AuthContextType {
  user: User | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (username: string, password: string) => Promise<{
    success: boolean;
    error?: string;
  }>;
  register: (data: {
    username: string;
    email: string;
    password: string;
    password2?: string;
    first_name?: string;
    last_name?: string;
    website?: string;
  }) => Promise<{
    success: boolean;
    error?: string;
  }>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

/**
 * Auth Provider Component
 * Provides auth context
 */
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  /**
   * Check if user is authenticated and load user data
   * Runs on mount and when auth state changes
   */
  const checkAuth = useCallback(async () => {
    if (!isAuthenticated()) {
      setUser(null);
      setIsLoading(false);
      return;
    }

    try {
      const response = await authAPI.me();
      
      if (response.data) {
        setUser(response.data as User);
      } else {
        // Token invalid - clear it
        clearTokens();
        setUser(null);
      }
    } catch (error) {
      console.error('Auth check failed:', error);
      clearTokens();
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  // Check auth on mount
  useEffect(() => {
    checkAuth();
  }, [checkAuth]);

  /**
   * Login user
   */
  const login = useCallback(async (username: string, password: string) => {
    try {
      const response = await authAPI.login(username, password);

      if (response.data) {
        setUser(response.data.user);
        return { success: true };
      } else {
        return {
          success: false,
          error: response.error?.message || 'Login failed',
        };
      }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Login failed',
      };
    }
  }, []);

  /**
   * Register new user
   */
  const register = useCallback(async (data: {
    username: string;
    email: string;
    password: string;
    first_name?: string;
    last_name?: string;
    website?: string;
  }) => {
    try {
      const response = await authAPI.register(data);

      if (response.data) {
        return { success: true };
      } else {
        // Format Django validation errors
        let errorMessage = 'Registration failed';
        
        if (response.error?.errors) {
          // Django returns errors as { field: [error1, error2] }
          const errors = Object.entries(response.error.errors)
            .map(([field, messages]) => `${field}: ${messages.join(', ')}`)
            .join('; ');
          errorMessage = errors;
        } else if (response.error?.message) {
          errorMessage = response.error.message;
        }

        return { success: false, error: errorMessage };
      }
    } catch (error) {
      return {
        success: false,
        error: error instanceof Error ? error.message : 'Registration failed',
      };
    }
  }, []);

  /**
   * Logout user
   */
  const logout = useCallback(async () => {
    try {
      await authAPI.logout();
    } finally {
      setUser(null);
      router.push('/login');
    }
  }, [router]);

  const value: AuthContextType = {
    user,
    isLoading,
    isAuthenticated: !!user,
    login,
    register,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

/**
 * useAuth Hook
 * Use this in components to access auth state and methods
 * 
 * Example:
 * const { user, login, logout, isLoading } = useAuth();
 */
export function useAuth() {
  const context = useContext(AuthContext);
  
  if (context === undefined) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  
  return context;
}