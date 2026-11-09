"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronLeft } from "lucide-react";
import { EmptyState, LoadingState } from "@/components/medical/states";
import { useCase } from "@/features/case/hooks";
import { t, tr } from "@/i18n";
import { caseStatusLine } from "./case-row";
import { CaseTitleEditor } from "./case-title-editor";
import { caseHref, caseSection } from "@/lib/case-routes";

/** The case title and a way back, shared by every case screen. There are no tabs: the Result screen is the one place. */
export function CaseFrame({ caseId, children }: { caseId: string; children: React.ReactNode }) {
  const pathname = usePathname();
  const { data: c, status } = useCase(caseId);

  if (status === "loading") return <LoadingState rows={2} />;
  if (!c) {
    return (
      <EmptyState
        title={t("case.notFoundTitle")}
        body={t("case.notFoundBody")}
        action={{ label: t("case.backCases"), href: "/cases" }}
      />
    );
  }

  const href = (path: string) => caseHref(caseId, `${path}`);

  // The case's own conversation is the home of the case: it draws its own title, and every other screen of the
  // case (analysis, report, questions, second opinion) is reached from its cards.
  if (caseSection(pathname, caseId) === "") return <>{children}</>;

  return (
    <div>
      <div data-no-print className="no-print mb-6 space-y-2">
        <Link href={href("")} className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground">
          <ChevronLeft aria-hidden className="size-4" /> {t("case.backConversation")}
        </Link>
        <CaseTitleEditor c={c} className="text-3xl sm:text-4xl" />
        <p className="text-sm text-muted-foreground">
          {t("case.word")} {c.code} · {tr(caseStatusLine[c.status])}
        </p>
      </div>

      {children}
    </div>
  );
}
