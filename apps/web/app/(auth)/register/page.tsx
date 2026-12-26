"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { FormError } from "@/components/ui/form-error";
import { Input } from "@/components/ui/input";
import { getSupabaseBrowserClient, isSupabaseAuthConfigured } from "@/lib/supabase";

export default function RegisterPage() {
  const router = useRouter();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [acceptedTerms, setAcceptedTerms] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submittedNotice, setSubmittedNotice] = useState<string | null>(null);
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [selectedPlan, setSelectedPlan] = useState<string | null>(null);

  useEffect(() => {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      const plan = params.get("plan");
      const interval = params.get("interval");
      if (plan) {
        setSelectedPlan(interval ? `${plan} (${interval}ly)` : plan);
      }
    }
  }, []);

  const configured = isSupabaseAuthConfigured();

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmittedNotice(null);

    const nextErrors: Record<string, string> = {};
    if (name.trim().length < 2) nextErrors.name = "Enter your display name (at least 2 characters).";
    if (!email.trim() || !email.includes("@")) nextErrors.email = "Enter a valid email address.";
    if (password.length < 8) nextErrors.password = "Use at least 8 characters for your password.";
    if (!acceptedTerms) nextErrors.terms = "You must confirm the StudyNest terms to continue.";

    setFieldErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) return;

    const supabase = getSupabaseBrowserClient();
    if (!supabase) {
      setError("Supabase Auth is not configured in this environment yet.");
      return;
    }

    setSubmitting(true);
    try {
      const { data, error: signUpErr } = await supabase.auth.signUp({
        email: email.trim(),
        password,
        options: {
          data: { display_name: name.trim() },
        },
      });
      if (signUpErr) {
        setError("Unable to complete registration. Please check your details and try again.");
        return;
      }
      if (data.session) {
        router.push("/onboarding");
      } else {
        setSubmittedNotice(
          "Account created. Check your email inbox for a verification link, then sign in."
        );
      }
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthShell
      title="Create your StudyNest account"
      subtitle="Start with a private workspace and verifiable source-grounded study tools."
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        {!configured && (
          <Alert variant="warning" title="Supabase Auth keys not configured">
            Configure <code>NEXT_PUBLIC_SUPABASE_URL</code> and{" "}
            <code>NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY</code> to enable live registration.
          </Alert>
        )}
        {selectedPlan && (
          <Alert variant="info" title={`Selected plan: ${selectedPlan}`}>
            Create your free account first—you can complete plan upgrade in Billing after
            onboarding.
          </Alert>
        )}
        {error && <Alert variant="error">{error}</Alert>}
        {submittedNotice && <Alert variant="success">{submittedNotice}</Alert>}

        <div>
          <label htmlFor="reg-name" className="mb-1.5 block text-xs font-medium text-foreground">
            Full name
          </label>
          <Input
            id="reg-name"
            autoComplete="name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            hasError={Boolean(fieldErrors.name)}
            placeholder="Ayesha Khan"
          />
          <FormError message={fieldErrors.name} />
        </div>

        <div>
          <label htmlFor="reg-email" className="mb-1.5 block text-xs font-medium text-foreground">
            Email address
          </label>
          <Input
            id="reg-email"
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
          <label htmlFor="reg-password" className="mb-1.5 block text-xs font-medium text-foreground">
            Password (minimum 8 characters)
          </label>
          <Input
            id="reg-password"
            type="password"
            autoComplete="new-password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            hasError={Boolean(fieldErrors.password)}
          />
          <FormError message={fieldErrors.password} />
        </div>

        <label className="flex items-start gap-2.5 text-xs text-muted">
          <input
            type="checkbox"
            checked={acceptedTerms}
            onChange={(e) => setAcceptedTerms(e.target.checked)}
            className="mt-0.5 h-4 w-4 rounded border-border accent-primary"
          />
          <span>
            I agree to use StudyNest with my own authorized study materials and accept the privacy
            and acceptable-use terms.
          </span>
        </label>
        <FormError message={fieldErrors.terms} />

        <Button type="submit" className="w-full" disabled={submitting}>
          {submitting ? "Creating account..." : "Create Free Account"}
        </Button>

        <p className="text-center text-xs text-muted">
          Already have an account?{" "}
          <Link href="/login" className="font-semibold text-primary hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}
