import React, { createContext, useContext, useEffect, useMemo, useState } from "react";

import { apiClient, tokenStorage } from "@/api/client";
import { TokenPairWithUser, User } from "@/api/types";

interface AuthContextValue {
  user: User | null;
  isLoading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    (async () => {
      const token = await tokenStorage.getAccessToken();
      if (!token) {
        setIsLoading(false);
        return;
      }
      try {
        const { data } = await apiClient.get<User>("/api/auth/me");
        setUser(data);
      } catch {
        await tokenStorage.clear();
      } finally {
        setIsLoading(false);
      }
    })();
  }, []);

  const applyAuthResponse = async (data: TokenPairWithUser) => {
    await tokenStorage.setTokens(data.access_token, data.refresh_token);
    setUser(data.user);
  };

  const login = async (email: string, password: string) => {
    const { data } = await apiClient.post<TokenPairWithUser>("/api/auth/login", { email, password });
    await applyAuthResponse(data);
  };

  const register = async (email: string, password: string, fullName: string) => {
    const { data } = await apiClient.post<TokenPairWithUser>("/api/auth/register", {
      email,
      password,
      full_name: fullName,
      role: "delivery",
    });
    await applyAuthResponse(data);
  };

  const logout = async () => {
    await tokenStorage.clear();
    setUser(null);
  };

  const value = useMemo(() => ({ user, isLoading, login, register, logout }), [user, isLoading]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
