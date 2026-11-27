import Link from "next/link";
import { t } from "@/i18n";

const links = () => [
  { href: "/admin/partners", label: "Clinics" },
  { href: "/admin/errors", label: t("admin.errors") },
  { href: "/admin/accuracy", label: t("admin.accuracy") },
  { href: "/admin/clinical-review", label: t("admin.clinicalReview") },
  { href: "/admin/support", label: "Privacy requests" },
];

/** The administrator's pages, one line (administrators only: each page checks this itself). */
export function AdminNav({ current }: { current: string }) {
  return (
    <nav aria-label={t("admin.pages")} className="flex flex-wrap gap-3 text-sm">
      {links().map((l) =>
        l.href === current ? (
          <span key={l.href} aria-current="page" className="font-medium">{l.label}</span>
        ) : (
          <Link key={l.href} href={l.href} className="text-muted-foreground underline-offset-4 hover:underline">{l.label}</Link>
        ),
      )}
    </nav>
  );
}
