import React, { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../api/client';
import type { User } from '../types';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  loading: boolean;
  demoOnly: boolean;
  setDemoOnly: (v: boolean) => void;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, fullName: string, password: string, role: 'analyst' | 'investigator') => Promise<void>;
  logout: () => void;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [token, setToken] = useState<string | null>(() => localStorage.getItem('trustx_token'));
  const [user, setUser] = useState<User | null>(() => {
    const raw = localStorage.getItem('trustx_user');
    try {
      return raw ? (JSON.parse(raw) as User) : null;
    } catch {
      return null;
    }
  });
  const [loading, setLoading] = useState<boolean>(!!token);
  const [demoOnly, setDemoOnly] = useState<boolean>(false);

  const refreshUser = async () => {
    if (!localStorage.getItem('trustx_token')) {
      setLoading(false);
      return;
    }
    try {
      const res = await api.get<User>('/api/auth/me');
      setUser(res.data);
      localStorage.setItem('trustx_user', JSON.stringify(res.data));
    } catch {
      localStorage.removeItem('trustx_token');
      localStorage.removeItem('trustx_user');
      setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void refreshUser();
  }, []);

  const login = async (email: string, password: string) => {
    const res = await api.post<{ access_token: string; user: User }>('/api/auth/login', { email, password });
    localStorage.setItem('trustx_token', res.data.access_token);
    localStorage.setItem('trustx_user', JSON.stringify(res.data.user));
    setToken(res.data.access_token);
    setUser(res.data.user);
  };

  const register = async (
    email: string,
    fullName: string,
    password: string,
    role: 'analyst' | 'investigator',
  ) => {
    const res = await api.post<{ access_token: string; user: User }>('/api/auth/register', {
      email,
      full_name: fullName,
      password,
      role,
    });
    localStorage.setItem('trustx_token', res.data.access_token);
    localStorage.setItem('trustx_user', JSON.stringify(res.data.user));
    setToken(res.data.access_token);
    setUser(res.data.user);
  };

  const logout = () => {
    localStorage.removeItem('trustx_token');
    localStorage.removeItem('trustx_user');
    setToken(null);
    setUser(null);
  };

  return (
    <AuthContext.Provider
      value={{ user, token, loading, demoOnly, setDemoOnly, login, register, logout, refreshUser }}
    >
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
