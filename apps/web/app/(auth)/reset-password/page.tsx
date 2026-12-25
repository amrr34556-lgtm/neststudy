import Link from "next/link";
import { AuthShell } from "@/components/shells/auth-shell";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";

export default function ResetPasswordPlaceholderPage() {
  return (
    <AuthShell
      title="Reset your password"
      subtitle="Recover access to your StudyNest workspace."
    >
      <div className="space-y-4">
        <Alert variant="info" title="Scheduled for Phase 2">
          Rate-limited password recovery and token redemption will be implemented in Phase 2.
        </Alert>
        <Link href="/login" className={buttonVariants({ variant: "secondary" })}>
          Return to Sign In
        </Link>
      </div>
    </AuthShell>
  );
}
