import Link from "next/link";
import { StudentShell } from "@/components/shells/student-shell";
import { Alert } from "@/components/ui/alert";
import { buttonVariants } from "@/components/ui/button";

export default function StudentDashboardPlaceholderPage() {
  return (
    <StudentShell pageTitle="Student Dashboard" breadcrumb="Workspace / Overview">
      <div className="space-y-4">
        <Alert variant="info" title="Development shell preview (Phase 1)">
          The Student Dashboard and authenticated workspace features will connect to real tenant
          data in Phases 2–7. No fake metrics are displayed here.
        </Alert>
        <Link href="/" className={buttonVariants({ variant: "secondary" })}>
          Return to Public Home
        </Link>
      </div>
    </StudentShell>
  );
}
