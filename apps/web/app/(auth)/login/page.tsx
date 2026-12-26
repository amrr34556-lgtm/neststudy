"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/form-error";
import { Input } from "@/components/ui/input";
import {
  getSafeRedirectPath,
  getSupabaseBrowserClient,
  isSupabaseAuthConfigured,
} from "@/lib/supabase";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<{ email?: string; password?: string }>({});

  const configured = isSupabaseAuthConfigured();

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const nextFieldErrors: { email?: string; password?: string } = {};
    if (!email.trim() || !email.includes("@")) {
      nextFieldErrors.email = "Enter a valid email address.";
    }
    if (password.length < 8) {
      nextFieldErrors.password = "Password must be at least 8 characters.";
    }
    setFieldErrors(nextFieldErrors);
    if (Object.keys(nextFieldErrors).length > 0) {
      return;
    }

    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setError("Supabase Auth is not configured in this environment yet.");
      return;
    }

    setSubmitting(true);
    try {
      const { error: authErr } = await supabase.auth.signInWithPassword({
        email: email.trim(),
        password,
      });
      if (authErr) {
        // Generic safe message (never reveal account existence)
        setError("Invalid email or password. Please try again.");
        return;
      }
      const params = new URLSearchParams(window.location.search);
      const nextPath = getSafeRedirectPath(params.get("next"), "/app");
      router.push(nextPath);
    } catch {
      setError("Sign-in is unavailable. Please try again later.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      title="Sign in to StudyNest"
      subtitle="Access your private subjects, indexed documents, and study tools."
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {!configured && (
          <Alert variant="warning" title="Supabase Auth keys not configured">
            Add <code>NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
            <code>NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY</code> to <code>apps/web/.env.local</code>{" "}
            to enable live sign-in.
          </Alert>
        )}

        {error && <Alert variant="error">{error}</Alert>}

        <div>
          <label htmlFor="login-email" className="mb-1.5 block text-xs font-medium text-foreground">
            Email address
          </label>
          <Input
            id="login-email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            hasError={Boolean(fieldErrors.email)}
            placeholder="you@university.edu"
          />
          <FormError message={fieldErrors.email} />
        </div>

        <div>
          <div className="mb-1.5 flex items-center justify-between">
            <label htmlFor="login-password" className="text-xs font-medium text-foreground">
              Password
            </label>
            <Link href="/reset-password" className="text-xs font-medium text-primary hover:underline">
              Forgot password?
            </Link>
          </div>
          <Input
            id="login-password"
            type="password"
            autoComplete="current-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            hasError={Boolean(fieldErrors.password)}
          />
          <FormError message={fieldErrors.password} />
        </div>

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Signing in..." : "Sign In"}
        </Button>

        <p className="text-center text-xs text-muted">
          New to StudyNest?{" "}
          <Link href="/register" className="font-semibold text-primary hover:underline">
            Create a free account
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}
