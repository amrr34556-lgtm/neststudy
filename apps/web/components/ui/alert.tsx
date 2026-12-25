import { AlertCircle, AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

type AlertVariant = "info" | "success" | "warning" | "error";

const STYLE_MAP: Record<AlertVariant, { container: string; icon: typeof Info }> = {
  info: {
    container: "border-status-info-border bg-status-info-bg text-status-info-fg",
    icon: Info,
  },
  success: {
    container: "border-status-success-border bg-status-success-bg text-status-success-fg",
    icon: CheckCircle2,
  },
  warning: {
    container: "border-status-warning-border bg-status-warning-bg text-status-warning-fg",
    icon: AlertTriangle,
  },
  error: {
    container: "border-status-error-border bg-status-error-bg text-status-error-fg",
    icon: AlertCircle,
  },
};

export function Alert({
  variant = "info",
  title,
  children,
  className,
}: {
  variant?: AlertVariant;
  title?: string;
  children: ReactNode;
  className?: string;
}) {
  const { container, icon: Icon } = STYLE_MAP[variant];
  const role = variant === "error" || variant === "warning" ? "alert" : "status";

  return (
    <div
      role={role}
      className={cn("flex gap-3 rounded-xl border p-4 text-sm", container, className)}
    >
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
      <div className="min-w-0 flex-1 space-y-1">
        {title && <p className="font-semibold">{title}</p>}
        <div className="leading-relaxed">{children}</div>
      </div>
    </div>
  );
}
