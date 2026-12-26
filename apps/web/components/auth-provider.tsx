"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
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
  const pathname = usePathname();
  const router = useRouter();
  const generation = useRef(0);
  const protectedRoute = /^\/(app|admin|onboarding)(?:\/|$)/.test(pathname);
  const configured = isSupabaseAuthConfigured();
  const [loading, setLoading] = useState(configured);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [email, setEmail] = useState<string | null>(null);
  const [me, setMe] = useState<MeResponse | null>(null);

  const hydrateMe = useCallback(async (token: string | null) => {
    const current = ++generation.current;
    if (!token) {
      setMe(null);
      return;
    }
    try {
      const data = await apiClient.getMe(token);
      if (generation.current === current) setMe(data);
    } catch {
      if (generation.current === current) setMe(null);
    }
  }, []);

  useEffect(() => {
    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setLoading(false);
      return;
    }

    const requests = generation;
    let active = true;
    let observed = false;
    let lastToken: string | null = null;
    let lastUser: string | null = null;
    void supabase.auth.getSession().then(async ({ data }) => {
      if (!active || observed) return;
      const token = data.session?.access_token ?? null;
      lastToken = token;
      lastUser = data.session?.user.id ?? null;
      setAccessToken(token);
      setEmail(data.session?.user?.email ?? null);
      await hydrateMe(token);
      if (active) setLoading(false);
    }).catch(() => { if (active && !observed) setLoading(false); });

    const { data: sub } = supabase.auth.onAuthStateChange((_event, session) => {
      if (!active) return;
      observed = true;
      const token = session?.access_token ?? null;
      if (token && token === lastToken) return;
      lastToken = token;
      const nextUser = session?.user.id ?? null;
      if (nextUser !== lastUser || !token) {
        setMe(null);
        setLoading(!!token);
      }
      lastUser = nextUser;
      setAccessToken(token);
      setEmail(session?.user?.email ?? null);
      void hydrateMe(token).finally(() => { if (active && token === lastToken) setLoading(false); });
    });

    return () => {
      active = false;
      requests.current++;
      sub.subscription.unsubscribe();
    };
  }, [hydrateMe]);

  const refreshMe = useCallback(async () => {
    await hydrateMe(accessToken);
  }, [accessToken, hydrateMe]);

  const signOut = useCallback(async () => {
    const supabase = getSupabaseBrowserClient();
    if (supabase) {
      const { error } = await supabase.auth.signOut();
      if (error) throw error;
    }
    setAccessToken(null);
    setEmail(null);
    setMe(null);
  }, []);

  const value = useMemo(
    () => ({ loading, configured, accessToken, email, me, refreshMe, signOut }),
    [loading, configured, accessToken, email, me, refreshMe, signOut]
  );

  useEffect(() => {
    if (protectedRoute && configured && !loading && !accessToken) {
      const next = pathname + window.location.search;
      router.replace("/login?next=" + encodeURIComponent(next));
    }
  }, [accessToken, configured, loading, pathname, protectedRoute, router]);

  if (protectedRoute) {
    let message: string | null = null;
    if (!configured) message = "Sign-in is unavailable in this environment.";
    else if (loading || !accessToken) message = "Checking your session...";
    else if (!me) message = "Your workspace could not be verified. Try signing in again.";
    else if (pathname.startsWith("/admin") && !me.is_admin) message = "Administrator access required.";
    if (message) return (
      <main id="main-content" className="mx-auto max-w-lg space-y-4 p-8">
        <p role="status">{message}</p>
        {accessToken && !loading && !me && (
          <button type="button" onClick={() => void refreshMe()}>Retry</button>
        )}
        <Link className="block text-primary underline" href={me ? "/app" : "/login"}>
          {me ? "Return to workspace" : "Sign in"}
        </Link>
      </main>
    );
  }

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
