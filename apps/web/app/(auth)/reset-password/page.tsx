"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/form-error";
import { Input } from "@/components/ui/input";
import { apiClient, ApiClientError } from "@/lib/api-client";
import { getSupabaseBrowserClient } from "@/lib/supabase";

export default function ResetPasswordPage() {
  const [email, setEmail] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setNotice(null);
    setFieldError(null);

    if (!email.trim() || !email.includes("@")) {
      setFieldError("Enter a valid email address.");
      return;
    }

    setSubmitting(true);
    try {
      // Rate-limited API check (never enumerates whether email exists)
      const res = await apiClient.requestPasswordReset(email.trim());
      const supabase = getSupabaseBrowserClient();
      if (supabase) {
        await supabase.auth.resetPasswordForEmail(email.trim(), {
          redirectTo: `${window.location.origin}/reset-password`,
        });
      }
      setNotice(res.message);
    } catch (err: unknown) {
      if (err instanceof ApiClientError && err.status === 429) {
        setError(err.message);
      } else {
        setNotice(
          "If an account matches that email address, a password reset link will be sent."
        );
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      title="Reset your password"
      subtitle="Enter your email address to receive a secure password recovery link."
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {error && <Alert variant="error">{error}</Alert>}
        {notice && <Alert variant="success">{notice}</Alert>}

        <div>
          <label htmlFor="reset-email" className="mb-1.5 block text-xs font-medium text-foreground">
            Email address
          </label>
          <Input
            id="reset-email"
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            hasError={Boolean(fieldError)}
            placeholder="you@university.edu"
          />
          <FormError message={fieldError} />
        </div>

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Sending link..." : "Send Reset Link"}
        </Button>

        <p className="text-center text-xs text-muted">
          Remembered your password?{" "}
          <Link href="/login" className="font-semibold text-primary hover:underline">
            Back to Sign In
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}
