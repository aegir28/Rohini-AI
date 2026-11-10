import { cn } from "@/lib/utils";

/** The first letter of a name (or, failing that, of an email), upper-cased. "?" only when there is nothing at all. */
export function initialOf(name?: string | null, email?: string | null): string {
  const source = (name ?? "").trim() || (email ?? "").trim();
  const first = Array.from(source)[0];
  return first ? first.toLocaleUpperCase() : "?";
}

/**
 * The person's circle: their first initial on the brand teal. The account has no photo yet; when one is connected it
 * goes here and the initial stays as the fallback.
 */
export function Avatar({ name, email, className }: { name?: string | null; email?: string | null; className?: string }) {
  return (
    <span
      aria-hidden
      data-testid="avatar"
      className={cn("grid size-8 shrink-0 place-items-center rounded-full bg-primary text-sm font-bold text-primary-foreground", className)}
    >
      {initialOf(name, email)}
    </span>
  );
}
