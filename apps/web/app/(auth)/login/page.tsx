import Link from "next/link";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";

export default function LoginPlaceholderPage() {
  return (
    <AuthShell
      title="Sign in to StudyNest"
      subtitle="Access your private subjects, documents, and study tools."
    >
      <div className="space-y-4">
        <Alert variant="info" title="Scheduled for Phase 2">
          Supabase email/password authentication and server-verified JWT session handling will be
          enabled in Phase 2.
        </Alert>
        <div className="flex flex-wrap gap-2">
          <Link href="/" className={buttonVariants({ variant: "secondary" })}>
            Back to Home
          </Link>
          <Link href="/pricing" className={buttonVariants({ variant: "ghost" })}>
            View Pricing
          </Link>
        </div>
      </div>
    </AuthShell>
  );
}
