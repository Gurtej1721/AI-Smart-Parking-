import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import { TokenResponse, UserSummary } from '../types';

interface AuthContextValue {
  user: UserSummary | null;
  token: string | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<UserSummary>;
  register: (payload: {
    email: string;
    full_name: string;
    password: string;
    phone?: string;
  }) => Promise<UserSummary>;
  logout: () => void;
  refreshProfile: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('smartpark_token'));
  const [user, setUser] = useState<UserSummary | null>(() => {
    const raw = localStorage.getItem('smartpark_user');
    if (!raw) return null;
    try {
      return JSON.parse(raw) as UserSummary;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState<boolean>(Boolean(token));

  const logout = useCallback(() => {
    localStorage.removeItem('smartpark_token');
    localStorage.removeItem('smartpark_user');
    setToken(null);
    setUser(null);
  }, []);

  const refreshProfile = useCallback(async () => {
    const storedToken = localStorage.getItem('smartpark_token');
    if (!storedToken) {
      setLoading(false);
      return;
    }
    try {
      const resp = await api.get<UserSummary>('/auth/me');
      setUser(resp.data);
      localStorage.setItem('smartpark_user', JSON.stringify(resp.data));
    } catch {
      logout();
    } finally {
      setLoading(false);
    }
  }, [logout]);

  useEffect(() => {
    void refreshProfile();
  }, [refreshProfile]);

  const persistSession = (data: TokenResponse): UserSummary => {
    localStorage.setItem('smartpark_token', data.access_token);
    localStorage.setItem('smartpark_user', JSON.stringify(data.user));
    setToken(data.access_token);
    setUser(data.user);
    return data.user;
  };

  const login = async (email: string, password: string): Promise<UserSummary> => {
    const resp = await api.post<TokenResponse>('/auth/login', { email, password });
    return persistSession(resp.data);
  };

  const register = async (payload: {
    email: string;
    full_name: string;
    password: string;
    phone?: string;
  }): Promise<UserSummary> => {
    const resp = await api.post<TokenResponse>('/auth/register', payload);
    return persistSession(resp.data);
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        loading,
        login,
        register,
        logout,
        refreshProfile,
      }}
    >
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
