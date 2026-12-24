import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react';
import type {
  AuthSession,
  AuthUser,
  LoginPayload,
  RegisterPayload,
  UserRole,
} from '../types';
import { authService } from '../services/authService';
import { setApiAccessToken, setApiRefreshToken, USE_MOCK_API } from '../services/apiClient';

interface AuthContextValue {
  user: AuthUser | null;
  isAuthenticated: boolean;
  isLoading: boolean;
  isMockSession: boolean;
  login: (payload: LoginPayload) => Promise<AuthUser>;
  register: (payload: RegisterPayload) => Promise<AuthUser>;
  demoLogin: (role: UserRole) => Promise<AuthUser>;
  logout: () => void;
  updateUserProfile: (partial: Partial<AuthUser>) => void;
}

const SESSION_STORAGE_KEY = 'veyra_session_v1';

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function readStoredSession(): AuthSession | null {
  try {
    const raw = sessionStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as AuthSession;
    if (!parsed?.user || !parsed?.accessToken) return null;
    if (!USE_MOCK_API && parsed.isMockSession) return null;
    return parsed;
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<AuthSession | null>(() =>
    readStoredSession()
  );
  const [isLoading, setIsLoading] = useState(false);

  useEffect(() => {
    if (!session || session.isMockSession) return;
    let active = true;
    setIsLoading(true);
    authService.restoreSession(session)
      .then((restored) => { if (active) setSession(restored); })
      .catch(() => { if (active) setSession(null); })
      .finally(() => { if (active) setIsLoading(false); });
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (session?.accessToken) {
      setApiAccessToken(session.accessToken);
      setApiRefreshToken(session.refreshToken ?? null);
      try {
        sessionStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(session));
      } catch {
        // Ignore storage quota errors
      }
    } else {
      setApiAccessToken(null);
      setApiRefreshToken(null);
      try {
        sessionStorage.removeItem(SESSION_STORAGE_KEY);
      } catch {
        // Ignore storage errors
      }
    }
  }, [session]);

  useEffect(() => {
    const onRefresh = (event: Event) => {
      const tokens = (event as CustomEvent<{ access_token: string; refresh_token: string }>).detail;
      setSession((current) => current ? { ...current, accessToken: tokens.access_token, refreshToken: tokens.refresh_token } : current);
    };
    const onExpired = () => setSession(null);
    window.addEventListener('veyra:tokens-refreshed', onRefresh);
    window.addEventListener('veyra:session-expired', onExpired);
    return () => {
      window.removeEventListener('veyra:tokens-refreshed', onRefresh);
      window.removeEventListener('veyra:session-expired', onExpired);
    };
  }, []);

  const login = useCallback(async (payload: LoginPayload) => {
    setIsLoading(true);
    try {
      const nextSession = await authService.login(payload);
      setSession(nextSession);
      return nextSession.user;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const register = useCallback(async (payload: RegisterPayload) => {
    setIsLoading(true);
    try {
      const nextSession = await authService.register(payload);
      setSession(nextSession);
      return nextSession.user;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const demoLogin = useCallback(async (role: UserRole) => {
    setIsLoading(true);
    try {
      const nextSession = await authService.demoLogin(role);
      setSession(nextSession);
      return nextSession.user;
    } finally {
      setIsLoading(false);
    }
  }, []);

  const logout = useCallback(() => {
    void authService.logout(session);
    setSession(null);
  }, [session]);

  const updateUserProfile = useCallback((partial: Partial<AuthUser>) => {
    setSession((prev) => {
      if (!prev) return prev;
      return {
        ...prev,
        user: { ...prev.user, ...partial } as AuthUser,
      };
    });
  }, []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user: session?.user ?? null,
      isAuthenticated: Boolean(session?.user),
      isLoading,
      isMockSession: session?.isMockSession ?? true,
      login,
      register,
      demoLogin,
      logout,
      updateUserProfile,
    }),
    [session, isLoading, login, register, demoLogin, logout, updateUserProfile]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return ctx;
}
