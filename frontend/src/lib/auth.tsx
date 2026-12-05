"use client";

import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { AuthActionResult, AuthUser, finoraApi, setUnauthorizedHandler } from "./api";

interface AuthContextValue {
  user: AuthUser | null;
  isLoading: boolean;
  isAuthenticated: boolean;
  login: (email: string, password: string) => Promise<AuthActionResult>;
  register: (email: string, password: string, fullName: string) => Promise<AuthActionResult>;
  logout: () => Promise<void>;
  refreshSession: () => Promise<AuthUser | null>;
}

const AuthContext = createContext<AuthContextValue>({
  user: null,
  isLoading: true,
  isAuthenticated: false,
  login: async () => ({ ok: false }),
  register: async () => ({ ok: false }),
  logout: async () => {},
  refreshSession: async () => null,
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const [user, setUser] = useState<AuthUser | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  const refreshSession = useCallback(async () => {
    const me = await finoraApi.getMe();
    setUser(me);
    return me;
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      setIsLoading(true);
      const me = await finoraApi.getMe();
      if (active) {
        setUser(me);
        setIsLoading(false);
      }
    })();

    setUnauthorizedHandler(() => {
      setUser(null);
      router.replace("/login");
    });

    return () => {
      active = false;
      setUnauthorizedHandler(null);
    };
  }, [router]);

  const login = useCallback(async (email: string, password: string): Promise<AuthActionResult> => {
    const res = await finoraApi.login(email, password);
    if (res.ok) {
      await refreshSession();
    }
    return res;
  }, [refreshSession]);

  const register = useCallback(async (email: string, password: string, fullName: string): Promise<AuthActionResult> => {
    const regRes = await finoraApi.register(email, password, fullName);
    if (!regRes.ok) {
      return regRes;
    }
    const loginRes = await finoraApi.login(email, password);
    if (loginRes.ok) {
      await refreshSession();
    }
    return loginRes;
  }, [refreshSession]);

  const logout = useCallback(async () => {
    await finoraApi.logout();
    setUser(null);
    router.replace("/login");
  }, [router]);

  return (
    <AuthContext.Provider
      value={{
        user,
        isLoading,
        isAuthenticated: Boolean(user),
        login,
        register,
        logout,
        refreshSession,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
