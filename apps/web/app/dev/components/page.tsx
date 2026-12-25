import { notFound } from "next/navigation";
import { DevComponentsShowcase } from "@/components/dev-components-showcase";
import { PublicShell } from "@/components/shells/public-shell";

export default function DevComponentsPage() {
  if (process.env.NODE_ENV === "production" && process.env.ENABLE_DEV_PREVIEW !== "true") {
    notFound();
  }

  return (
    <PublicShell>
      <DevComponentsShowcase />
    </PublicShell>
  );
}
