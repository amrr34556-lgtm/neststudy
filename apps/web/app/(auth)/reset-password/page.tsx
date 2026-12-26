"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/form-error";
import { Input } from "@/components/ui/input";
import { apiClient, ApiClientError } from "@/lib/api-client";
import { getSupabaseBrowserClient } from "@/lib/supabase";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [mode, setMode] = useState<"request" | "redeem">("request");
  const [email, setEmail] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [fieldError, setFieldError] = useState<string | null>(null);

  useEffect(() => {
    const supabase = getSupabaseBrowserClient();
    if (!supabase) return;
    if (typeof window !== "undefined" && window.location.hash.includes("type=recovery")) {
      setMode("redeem");
    }
    const { data: sub } = supabase.auth.onAuthStateChange((event) => {
      if (event === "PASSWORD_RECOVERY") {
        setMode("redeem");
      }
    });
    return () => sub.subscription.unsubscribe();
  }, []);

  async function handleRequestReset(e: FormEvent) {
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
      const res = await apiClient.requestPasswordReset(email.trim());
      const supabase = getSupabaseBrowserClient();
      if (!supabase) throw new Error("Unavailable");
      const { error: deliveryError } = await supabase.auth.resetPasswordForEmail(email.trim(), {
          redirectTo: `${window.location.origin}/reset-password`,
      });
      if (deliveryError) throw deliveryError;
      setNotice(res.message);
    } catch (err: unknown) {
      if (err instanceof ApiClientError && err.status === 429) {
        setError(err.message);
      } else {
        setError("We could not confirm the reset request. Please try again later.");
      }
    } finally {
      setSubmitting(false);
    }
  }

  async function handleRedeemPassword(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setFieldError(null);
    if (newPassword.length < 8) {
      setFieldError("New password must be at least 8 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setFieldError("Passwords do not match.");
      return;
    }
    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setError("Supabase Auth is not configured in this environment.");
      return;
    }
    setSubmitting(true);
    try {
      const { error: updateErr } = await supabase.auth.updateUser({ password: newPassword });
      if (updateErr) {
        setError("Your recovery link may have expired. Request a new password reset link.");
        return;
      }
      const { error: signOutError } = await supabase.auth.signOut();
      if (signOutError) {
        setError("Your password changed, but we could not sign you out. Please sign out in Settings.");
        return;
      }
      setNotice("Password updated successfully. Redirecting to sign in...");
      setTimeout(() => router.replace("/login"), 1200);
    } catch {
      setError("Could not confirm the password update. Check your connection and try again.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      title={mode === "redeem" ? "Set a new password" : "Reset your password"}
      subtitle={
        mode === "redeem"
          ? "Choose a strong new password for your StudyNest account."
          : "Enter your email address to receive a secure password recovery link."
      }
    >
      {mode === "redeem" ? (
        <form onSubmit={handleRedeemPassword} noValidate className="space-y-4">
          {error && <Alert variant="error">{error}</Alert>}
          {notice && <Alert variant="success">{notice}</Alert>}
          <div>
            <label htmlFor="new-pw" className="mb-1.5 block text-xs font-medium text-foreground">
              New password (minimum 8 characters)
            </label>
            <Input
              id="new-pw"
              type="password"
              autoComplete="new-password"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              hasError={Boolean(fieldError)}
            />
          </div>
          <div>
            <label htmlFor="confirm-pw" className="mb-1.5 block text-xs font-medium text-foreground">
              Confirm new password
            </label>
            <Input
              id="confirm-pw"
              type="password"
              autoComplete="new-password"
              value={confirmPassword}
              onChange={(e) => setConfirmPassword(e.target.value)}
              hasError={Boolean(fieldError)}
            />
            <FormError message={fieldError} />
          </div>
          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Updating password..." : "Update Password"}
          </Button>
        </form>
      ) : (
        <form onSubmit={handleRequestReset} noValidate className="space-y-4">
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
      )}
    </AuthShell>
  );
}
