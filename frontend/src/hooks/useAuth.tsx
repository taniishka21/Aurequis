import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { apiClient } from '../services/api';
import type { AuthResponse, User } from '../types/api';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    organization?: string;
  }) => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('aureqis_token'));
  const [loading, setLoading] = useState<boolean>(Boolean(localStorage.getItem('aureqis_token')));

  const logout = useCallback(() => {
    localStorage.removeItem('aureqis_token');
    setToken(null);
    setUser(null);
  }, []);

  const refreshUser = useCallback(async () => {
    const saved = localStorage.getItem('aureqis_token');
    if (!saved) {
      setLoading(false);
      return;
    }
    try {
      const res = await apiClient.get<User>('/api/auth/me');
      setUser(res.data);
      setToken(saved);
    } catch {
      logout();
    } finally {
      setLoading(false);
    }
  }, [logout]);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = useCallback(async (email: string, password: string) => {
    const res = await apiClient.post<AuthResponse>('/api/auth/login', { email, password });
    localStorage.setItem('aureqis_token', res.data.access_token);
    setToken(res.data.access_token);
    setUser(res.data.user);
  }, []);

  const register = useCallback(
    async (payload: {
      email: string;
      full_name: string;
      password: string;
      organization?: string;
    }) => {
      const res = await apiClient.post<AuthResponse>('/api/auth/register', payload);
      localStorage.setItem('aureqis_token', res.data.access_token);
      setToken(res.data.access_token);
      setUser(res.data.user);
    },
    []
  );

  return (
    <AuthContext.Provider value={{ user, token, loading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used inside AuthProvider');
  }
  return ctx;
}
