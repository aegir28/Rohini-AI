"use client";

import Link from "next/link";
import type { LucideIcon } from "lucide-react";
import { ChevronRight } from "lucide-react";
import { cn } from "@/lib/utils";

/**
 * The building blocks of the Settings screen, in the style of a phone's own settings: a rounded card holds a group of
 * rows; every row is one tap target at least 56px tall with an icon on the left, a label, a short value and a chevron.
 */
export function SettingsCard({ label, children, testId }: { label: string; children: React.ReactNode; testId?: string }) {
  return (
    <ul aria-label={label} data-testid={testId} className="divide-y overflow-hidden rounded-3xl border bg-card">
      {children}
    </ul>
  );
}

const rowClass =
  "flex min-h-14 w-full items-center gap-3 px-4 py-2.5 text-left text-base transition-colors hover:bg-card-raised focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring";

function IconTile({ icon: Icon, tone }: { icon: LucideIcon; tone?: "danger" | "accent" }) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-9 shrink-0 items-center justify-center rounded-full",
        tone === "danger" ? "bg-urgent/10 text-urgent" : tone === "accent" ? "bg-primary text-primary-foreground" : "bg-secondary text-foreground",
      )}
    >
      <Icon className="size-5" />
    </span>
  );
}

export function SettingsRow({
  icon,
  label,
  value,
  onClick,
  href,
  tone,
  testId,
}: {
  icon: LucideIcon;
  label: string;
  value?: React.ReactNode;
  onClick?: () => void;
  href?: string;
  tone?: "danger" | "accent";
  testId?: string;
}) {
  const body = (
    <>
      <IconTile icon={icon} tone={tone} />
      <span className={cn("min-w-0 flex-1 font-medium", tone === "danger" && "text-urgent")}>{label}</span>
      {value !== undefined && value !== "" && <span className="max-w-[45%] truncate text-muted-foreground">{value}</span>}
      <ChevronRight aria-hidden className="size-5 shrink-0 text-muted-foreground" />
    </>
  );
  return (
    <li>
      {href ? (
        <Link href={href} className={rowClass} data-testid={testId}>{body}</Link>
      ) : (
        <button type="button" onClick={onClick} className={rowClass} data-testid={testId}>{body}</button>
      )}
    </li>
  );
}

/** A row whose right side is a control (a switch, a picker) instead of a chevron. */
export function SettingsControlRow({ icon, children, testId }: { icon: LucideIcon; children: React.ReactNode; testId?: string }) {
  return (
    <li className="flex min-h-14 items-center gap-3 px-4 py-2" data-testid={testId}>
      <IconTile icon={icon} />
      {children}
    </li>
  );
}
