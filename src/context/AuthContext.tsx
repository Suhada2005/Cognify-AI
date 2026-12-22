'use client';

import React, { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { cognifyApi, tokenStorage, AuthUser } from '@/lib/api';

interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    password: string;
    full_name: string;
    institution?: string;
    major?: string;
  }) => Promise<void>;
  loginWithGoogle: (idToken: string) => Promise<void>;
  logout: () => Promise<void>;
  updateProfile: (payload: {
    full_name?: string;
    institution?: string;
    major?: string;
  }) => Promise<AuthUser>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = tokenStorage.getAccessToken();
    if (!token) {
      setUser(null);
      setIsLoading(false);
      return;
    }
    try {
      const me = await cognifyApi.getMe();
      setUser(me);
    } catch {
      tokenStorage.clearTokens();
      setUser(null);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function initAuth() {
      const token = tokenStorage.getAccessToken();
      if (!token) {
        if (!cancelled) {
          setUser(null);
          setIsLoading(false);
        }
        return;
      }
      try {
        const me = await cognifyApi.getMe();
        if (!cancelled) setUser(me);
      } catch {
        tokenStorage.clearTokens();
        if (!cancelled) setUser(null);
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    }
    initAuth();

    const handleExpired = () => {
      setUser(null);
    };
    window.addEventListener('cognify-auth-expired', handleExpired);
    return () => {
      cancelled = true;
      window.removeEventListener('cognify-auth-expired', handleExpired);
    };
  }, []);

  const login = async (email: string, password: string) => {
    const res = await cognifyApi.login({ email, password });
    tokenStorage.setTokens(res.access_token, res.refresh_token);
    setUser(res.user);
  };

  const register = async (payload: {
    email: string;
    password: string;
    full_name: string;
    institution?: string;
    major?: string;
  }) => {
    const res = await cognifyApi.register(payload);
    tokenStorage.setTokens(res.access_token, res.refresh_token);
    setUser(res.user);
  };

  const loginWithGoogle = async (idToken: string) => {
    const res = await cognifyApi.googleLogin(idToken);
    tokenStorage.setTokens(res.access_token, res.refresh_token);
    setUser(res.user);
  };

  const logout = async () => {
    await cognifyApi.logout();
    setUser(null);
  };

  const updateProfile = async (payload: {
    full_name?: string;
    institution?: string;
    major?: string;
  }) => {
    const updated = await cognifyApi.updateMe(payload);
    setUser(updated);
    return updated;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        isAuthenticated: Boolean(user),
        isLoading,
        login,
        register,
        loginWithGoogle,
        logout,
        updateProfile,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
