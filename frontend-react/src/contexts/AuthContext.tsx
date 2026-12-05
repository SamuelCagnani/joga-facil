import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from 'react';
import type { ReactNode } from 'react';
import { ApiError, clearToken, getToken, setToken } from '../lib/api';
import { authApi } from '../lib/services';
import {
  UNAUTHORIZED_EVENT,
  USER_STORAGE_KEY,
} from '../lib/constants';
import type {
  AuthResponse,
  LoginPayload,
  RegisterPayload,
  Role,
  User,
} from '../types';

interface AuthContextValue {
  user: User | null;
  token: string | null;
  status: 'loading' | 'ready';
  isAuthenticated: boolean;
  notice: string | null;
  login: (payload: LoginPayload) => Promise<User>;
  register: (payload: RegisterPayload) => Promise<User>;
  logout: () => void;
  refreshUser: () => Promise<void>;
  hasRole: (...roles: Role[]) => boolean;
  clearNotice: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function readStoredUser(): User | null {
  try {
    const raw = localStorage.getItem(USER_STORAGE_KEY);
    if (!raw) {
      return null;
    }
    const parsed = JSON.parse(raw) as User;
    return parsed && parsed.id && parsed.role ? parsed : null;
  } catch {
    return null;
  }
}

function storeUser(user: User) {
  localStorage.setItem(USER_STORAGE_KEY, JSON.stringify(user));
}

function removeStoredUser() {
  localStorage.removeItem(USER_STORAGE_KEY);
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(() =>
    getToken() ? readStoredUser() : null,
  );
  const [token, setTokenState] = useState<string | null>(() => getToken());
  const [status, setStatus] = useState<'loading' | 'ready'>('loading');
  const [notice, setNotice] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;

    const handleUnauthorized = () => {
      if (cancelled) {
        return;
      }
      removeStoredUser();
      clearToken();
      setTokenState(null);
      setUser(null);
      setStatus('ready');
      setNotice('Sua sessão expirou. Entre novamente para continuar.');
    };

    window.addEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);

    const storedToken = getToken();
    if (!storedToken) {
      setStatus('ready');
      return () => {
        cancelled = true;
        window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
      };
    }

    authApi
      .me()
      .then((currentUser) => {
        if (cancelled) {
          return;
        }
        setUser(currentUser);
        storeUser(currentUser);
        setStatus('ready');
      })
      .catch((error) => {
        if (cancelled) {
          return;
        }
        if (
          error instanceof ApiError &&
          (error.status === 401 || error.status === 403)
        ) {
          removeStoredUser();
          clearToken();
          setTokenState(null);
          setUser(null);
        }
        setStatus('ready');
      });

    return () => {
      cancelled = true;
      window.removeEventListener(UNAUTHORIZED_EVENT, handleUnauthorized);
    };
  }, []);

  const applySession = useCallback((response: AuthResponse) => {
    setToken(response.token);
    setTokenState(response.token);
    setUser(response.user);
    storeUser(response.user);
    setStatus('ready');
    setNotice(null);
    return response.user;
  }, []);

  const login = useCallback(
    async (payload: LoginPayload) => {
      const response = await authApi.login(payload);
      return applySession(response);
    },
    [applySession],
  );

  const register = useCallback(
    async (payload: RegisterPayload) => {
      const response = await authApi.register(payload);
      return applySession(response);
    },
    [applySession],
  );

  const logout = useCallback(() => {
    clearToken();
    removeStoredUser();
    setTokenState(null);
    setUser(null);
    setStatus('ready');
    setNotice(null);
  }, []);

  const refreshUser = useCallback(async () => {
    const currentUser = await authApi.me();
    setUser(currentUser);
    storeUser(currentUser);
  }, []);

  const hasRole = useCallback(
    (...roles: Role[]) => Boolean(user && roles.includes(user.role)),
    [user],
  );

  const clearNotice = useCallback(() => setNotice(null), []);

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      token,
      status,
      isAuthenticated: Boolean(user && token),
      notice,
      login,
      register,
      logout,
      refreshUser,
      hasRole,
      clearNotice,
    }),
    [
      user,
      token,
      status,
      notice,
      login,
      register,
      logout,
      refreshUser,
      hasRole,
      clearNotice,
    ],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth precisa ser usado dentro de AuthProvider');
  }
  return context;
}
