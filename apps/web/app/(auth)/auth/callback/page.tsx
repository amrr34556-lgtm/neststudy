"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";
import { getSafeRedirectPath, getSupabaseBrowserClient } from "@/lib/supabase";

export default function AuthCallbackPage() {
  const router = useRouter();
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setError("Supabase Auth is not configured in this environment.");
      return;
    }

    const params = new URLSearchParams(window.location.search);
    const code = params.get("code");
    const nextPath = getSafeRedirectPath(params.get("next"), "/onboarding");

    if (!code) {
      void supabase.auth.getSession().then(({ data, error }) => {
        if (!error && data.session) router.replace(nextPath);
        else setError("No active session. Please sign in again.");
      }).catch(() => setError("Could not verify your session."));
      return;
    }

    supabase.auth
      .exchangeCodeForSession(code)
      .then(({ error: exchangeErr }) => {
        if (exchangeErr) {
          setError("Authentication link is invalid or expired. Please sign in again.");
          return;
        }
        router.replace(nextPath);
      })
      .catch(() => setError("Unable to complete authentication callback."));
  }, [router]);

  return (
    <AuthShell
      title="Completing sign-in"
      subtitle="Verifying your authentication session safely."
    >
      {error ? (
        <div className="space-y-4">
          <Alert variant="error">{error}</Alert>
          <Link href="/login" className={buttonVariants({ variant: "primary", className: "w-full" })}>
            Return to Sign In
          </Link>
        </div>
      ) : (
        <Alert variant="info">Verifying your session and redirecting...</Alert>
      )}
    </AuthShell>
  );
}
