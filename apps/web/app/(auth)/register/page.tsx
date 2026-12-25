import Link from "next/link";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";

export default function RegisterPlaceholderPage() {
  return (
    <AuthShell
      title="Create your StudyNest account"
      subtitle="Start with a private workspace and source-grounded AI study tools."
    >
      <div className="space-y-4">
        <Alert variant="info" title="Scheduled for Phase 2">
          Account registration, verification, and onboarding persistence will be activated in Phase
          2. Paid checkout activates only after Phase 8 billing approval.
        </Alert>
        <div className="flex flex-wrap gap-2">
          <Link href="/" className={buttonVariants({ variant: "secondary" })}>
            Back to Home
          </Link>
          <Link href="/login" className={buttonVariants({ variant: "ghost" })}>
            Sign In
          </Link>
        </div>
      </div>
    </AuthShell>
  );
}
