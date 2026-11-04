"use client";

import { useEffect, useRef, useState } from "react";
import { MessageCircle, Share2, Download } from "lucide-react";
import { Button, buttonVariants } from "@/components/ui/button";
import { CaseChatSheet } from "@/components/chat/case-chat-sheet";
import { useCase } from "@/features/case/hooks";
import { useUiLang } from "@/features/family/language";
import { tc } from "@/i18n/chat-text";
import { ta } from "@/i18n/app-text";
import { cn } from "@/lib/utils";
import { PrintLink } from "@/components/report/print-link";
import { t } from "@/i18n";

export function StickyActions({ caseId }: { caseId: string }) {
  const [visible, setVisible] = useState(true);
  const [chatOpen, setChatOpen] = useState(false);
  const { data: theCase } = useCase(caseId);
  const uiLang = useUiLang();
  const lang = theCase?.reportLanguage ?? uiLang;
  const lastY = useRef(0);

  useEffect(() => {
    const onScroll = () => {
      const y = window.scrollY;
      setVisible(y < lastY.current || y < 120);
      lastY.current = y;
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, [lastY]);

  const share = async () => {
    const data = { title: "Rohini AI report", text: "My Rohini AI case report", url: window.location.href };
    if (navigator.share) await navigator.share(data).catch(() => undefined);
    else await navigator.clipboard?.writeText(window.location.href);
  };

  return (
    <aside
      aria-label={t("sticky.aria")}
      className={cn(
        "no-print fixed inset-x-3 bottom-3 z-30 flex items-center justify-center gap-2 rounded-2xl border bg-background/95 p-2 shadow-lg backdrop-blur transition-transform duration-200 sm:inset-x-auto sm:right-6 sm:bottom-6 sm:flex-col sm:items-stretch sm:p-2",
        !visible && "translate-y-[calc(100%+1rem)] sm:translate-y-0 sm:opacity-60",
      )}
    >
      <PrintLink caseId={caseId} testId="sticky-download" className={cn(buttonVariants({ size: "sm" }), "min-h-11 flex-1 rounded-xl sm:flex-none")}>
        <Download aria-hidden data-icon="inline-start" />
        <span className="hidden sm:inline">{ta("sticky.download", {}, lang)}</span>
        <span className="sm:hidden">{t("sticky.pdf")}</span>
      </PrintLink>
      <Button type="button" size="sm" variant="outline" onClick={share} className="min-h-11 flex-1 rounded-xl sm:flex-none" aria-label={t("sticky.shareAria")}>
        <Share2 aria-hidden data-icon="inline-start" />
        <span className="hidden sm:inline">{t("sticky.share")}</span>
      </Button>
      <Button type="button" size="sm" variant="outline" onClick={() => setChatOpen(true)} data-testid="sticky-ask" className="min-h-11 flex-1 rounded-xl sm:flex-none">
        <MessageCircle aria-hidden data-icon="inline-start" />
        <span className="hidden sm:inline">{tc("chat.askLong", {}, lang)}</span>
        <span className="sm:hidden">{tc("chat.ask", {}, lang)}</span>
      </Button>
      <CaseChatSheet caseId={caseId} open={chatOpen} onOpenChange={setChatOpen} />
    </aside>
  );
}
