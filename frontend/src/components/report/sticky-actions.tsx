"use client";

import { useEffect, useRef, useState } from "react";
import { MessageCircle, Share2, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export function StickyActions({ caseId }: { caseId: string }) {
  const [visible, setVisible] = useState(true);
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
    const data = { title: "SevoAI report", text: "My SevoAI case report", url: window.location.href };
    if (navigator.share) await navigator.share(data).catch(() => undefined);
    else await navigator.clipboard?.writeText(window.location.href);
  };

  return (
    <aside
      aria-label="Report actions"
      className={cn(
        "no-print fixed inset-x-3 bottom-3 z-30 flex items-center justify-center gap-2 rounded-2xl border bg-background/95 p-2 shadow-lg backdrop-blur transition-transform duration-200 sm:inset-x-auto sm:right-6 sm:bottom-6 sm:flex-col sm:items-stretch sm:p-2",
        !visible && "translate-y-[calc(100%+1rem)] sm:translate-y-0 sm:opacity-60",
      )}
    >
      <Button asChild size="sm" className="min-h-11 flex-1 rounded-xl sm:flex-none">
        <a href={`/cases/${caseId}/print`} target="_blank" rel="noopener" data-testid="sticky-download">
          <Download aria-hidden data-icon="inline-start" />
          <span className="hidden sm:inline">Download PDF</span>
          <span className="sm:hidden">PDF</span>
        </a>
      </Button>
      <Button type="button" size="sm" variant="outline" onClick={share} className="min-h-11 flex-1 rounded-xl sm:flex-none" aria-label="Share report">
        <Share2 aria-hidden data-icon="inline-start" />
        <span className="hidden sm:inline">Share</span>
      </Button>
      <Button asChild type="button" size="sm" variant="outline" className="min-h-11 flex-1 rounded-xl sm:flex-none">
        <a href={`/cases/${caseId}`}>
          <MessageCircle aria-hidden data-icon="inline-start" />
          <span className="hidden sm:inline">Ask about your case</span>
          <span className="sm:hidden">Ask</span>
        </a>
      </Button>
    </aside>
  );
}
