import Link from "next/link";

const LINKS = [
  { href: "/admin/errors", label: "Errors" },
  { href: "/admin/accuracy", label: "Accuracy" },
  { href: "/admin/clinical-review", label: "Clinical review" },
];

/** The administrator's pages, one line (administrators only: each page checks this itself). */
export function AdminNav({ current }: { current: string }) {
  return (
    <nav aria-label="Administrator pages" className="flex flex-wrap gap-3 text-sm">
      {LINKS.map((l) =>
        l.href === current ? (
          <span key={l.href} aria-current="page" className="font-medium">{l.label}</span>
        ) : (
          <Link key={l.href} href={l.href} className="text-muted-foreground underline-offset-4 hover:underline">{l.label}</Link>
        ),
      )}
    </nav>
  );
}
