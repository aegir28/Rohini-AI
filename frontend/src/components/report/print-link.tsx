"use client";

import Link from "next/link";
import type { ReactNode } from "react";
import { IS_APP, caseHref } from "@/lib/case-routes";

/**
 * The link to the printable report. On the website it opens a new tab. In the phone app it stays inside the app: a new
 * tab would open the phone's browser, which has no sign-in and not the app's colours (see lib/app/print.ts).
 */
export function PrintLink({
  caseId,
  className,
  testId,
  children,
}: {
  caseId: string;
  className?: string;
  testId?: string;
  children: ReactNode;
}) {
  const href = caseHref(caseId, "/print");
  if (IS_APP) {
    return (
      <Link href={href} className={className} data-testid={testId}>
        {children}
      </Link>
    );
  }
  return (
    <a href={href} target="_blank" rel="noopener" className={className} data-testid={testId}>
      {children}
    </a>
  );
}
