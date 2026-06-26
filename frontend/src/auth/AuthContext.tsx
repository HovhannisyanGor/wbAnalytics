import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { api, setAuthFailureHandler, tokenStore } from "../api/client";

interface AuthState {
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [isAuthenticated, setAuthenticated] = useState<boolean>(
    () => !!tokenStore.access,
  );

  const logout = useCallback(() => {
    tokenStore.clear();
    setAuthenticated(false);
  }, []);

  useEffect(() => {
    setAuthFailureHandler(() => setAuthenticated(false));
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await api.login(email, password);
    tokenStore.set(tokens);
    setAuthenticated(true);
  }, []);

  const register = useCallback(async (email: string, password: string) => {
    await api.register(email, password);
    const tokens = await api.login(email, password);
    tokenStore.set(tokens);
    setAuthenticated(true);
  }, []);

  const value = useMemo(
    () => ({ isAuthenticated, login, register, logout }),
    [isAuthenticated, login, register, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
