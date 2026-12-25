import { cva, type VariantProps } from "class-variance-authority";
import type { HTMLAttributes } from "react";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium",
  {
    variants: {
      variant: {
        default: "border-border bg-selected text-foreground",
        primary: "border-transparent bg-primary text-primary-foreground",
        success: "border-status-success-border bg-status-success-bg text-status-success-fg",
        warning: "border-status-warning-border bg-status-warning-bg text-status-warning-fg",
        error: "border-status-error-border bg-status-error-bg text-status-error-fg",
        info: "border-status-info-border bg-status-info-bg text-status-info-fg",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  }
);

export interface BadgeProps
  extends HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
