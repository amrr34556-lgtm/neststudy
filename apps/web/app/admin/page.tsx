import Link from "next/link";
import { AdminShell } from "@/components/shells/admin-shell";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";

export default function AdminOverviewPlaceholderPage() {
  return (
    <AdminShell pageTitle="Admin Overview">
      <div className="space-y-4">
        <Alert variant="warning" title="Role-restricted console (Phase 9)">
          Server-verified platform admin authentication, operational metrics, and audit logs will
          be implemented in Phases 2 and 9.
        </Alert>
        <Link href="/" className={buttonVariants({ variant: "secondary" })}>
          Return to Public Home
        </Link>
      </div>
    </AdminShell>
  );
}
