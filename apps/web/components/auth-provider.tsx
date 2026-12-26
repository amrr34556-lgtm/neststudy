"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiClient, type MeResponse } from "@/lib/api-client";
import { getSupabaseBrowserClient, isSupabaseAuthConfigured } from "@/lib/supabase";

interface AuthContextValue {
  loading: boolean;
  configured: boolean;
  accessToken: string | null;
  email: string | null;
  me: MeResponse | null;
  refreshMe: () => Promise<void>;
  signOut: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const configured = isSupabaseAuthConfigured();
  const [loading, setLoading] = useState(configured);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [email, setEmail] = useState<string | null>(null);
  const [me, setMe] = useState<MeResponse | null>(null);

  const hydrateMe = useCallback(async (token: string | null) => {
    if (!token) {
      setMe(null);
      return;
    }
    try {
      const data = await apiClient.getMe(token);
      setMe(data);
    } catch {
      setMe(null);
    }
  }, []);

  useEffect(() => {
    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setLoading(false);
      return;
    }

    let active = true;
    void supabase.auth.getSession().then(async ({ data }) => {
      if (!active) return;
      const token = data.session?.access_token ?? null;
      setAccessToken(token);
      setEmail(data.session?.user?.email ?? null);
      await hydrateMe(token);
      if (active) setLoading(false);
    });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      const token = session?.access_token ?? null;
      setAccessToken(token);
      setEmail(session?.user?.email ?? null);
      void hydrateMe(token);
    });

    return () => {
      active = false;
      sub.subscription.unsubscribe();
    };
  }, [hydrateMe]);

  const refreshMe = useCallback(async () => {
    await hydrateMe(accessToken);
  }, [accessToken, hydrateMe]);

  const signOut = useCallback(async () => {
    const supabase = getSupabaseBrowserClient();
    if (supabase) {
      await supabase.auth.signOut();
    }
    setAccessToken(null);
    setEmail(null);
    setMe(null);
  }, []);

  const value = useMemo(
    () => ({ loading, configured, accessToken, email, me, refreshMe, signOut }),
    [loading, configured, accessToken, email, me, refreshMe, signOut]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
