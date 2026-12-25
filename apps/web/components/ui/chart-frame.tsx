import type { ReactNode } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export function ChartFrame({
  title,
  description,
  accessibleSummary,
  children,
  headerAction,
}: {
  title: string;
  description?: string;
  accessibleSummary: string;
  children: ReactNode;
  headerAction?: ReactNode;
}) {
  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-4">
        <div className="space-y-1">
          <CardTitle>{title}</CardTitle>
          {description && <CardDescription>{description}</CardDescription>}
        </div>
        {headerAction}
      </CardHeader>
      <CardContent>
        <div role="img" aria-label={accessibleSummary} className="w-full overflow-x-auto">
          {children}
        </div>
        <p className="sr-only">{accessibleSummary}</p>
      </CardContent>
    </Card>
  );
}
