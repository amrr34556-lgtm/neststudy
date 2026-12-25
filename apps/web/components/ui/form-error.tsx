import { AlertCircle } from "lucide-react";
import { cn } from "@/lib/utils";

export function FormError({
  id,
  message,
  className,
}: {
  id?: string;
  message?: string | null;
  className?: string;
}) {
  if (!message) {
    return null;
  }
  return (
    <p
      id={id}
      role="alert"
      className={cn(
        "mt-1.5 flex items-center gap-1.5 text-xs font-medium text-status-error-fg",
        className
      )}
    >
      <AlertCircle className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
      <span>{message}</span>
    </p>
  );
}
