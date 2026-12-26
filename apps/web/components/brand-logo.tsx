import Image from "next/image";
import Link from "next/link";
import { cn } from "@/lib/utils";

export function BrandLogo({
  href = "/",
  className,
  subtitle,
}: {
  href?: string;
  className?: string;
  subtitle?: string;
}) {
  return (
    <Link
      href={href}
      className={cn(
        "inline-flex items-center gap-2.5 rounded-lg font-display font-bold text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        className
      )}
    >
      <span className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-xl border border-border/60 bg-white shadow-sm">
        <Image
          src="/images/studynest-logo.jpg"
          alt="StudyNest logo"
          width={36}
          height={36}
          className="h-9 w-9 object-cover"
          priority
        />
      </span>
      <span className="flex flex-col leading-tight">
        <span className="text-base tracking-tight">StudyNest</span>
        {subtitle && (
          <span className="text-[11px] font-medium text-muted">{subtitle}</span>
        )}
      </span>
    </Link>
  );
}
