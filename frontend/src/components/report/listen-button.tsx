"use client";

import { Square, Volume2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import { useSpeech } from "@/features/speech/speak";
import { t } from "@/i18n";
import { cn } from "@/lib/utils";

/**
 * "Listen": reads the short result aloud in the report's language, with a voice on the device itself (see
 * features/speech/speak.ts). It is not shown at all when the device has no such voice, so it never fails in front of
 * the person.
 */
export function ListenButton({ lines, lang, className }: { lines: readonly string[]; lang: Lang; className?: string }) {
  const speech = useSpeech(lang);
  if (!speech.available || lines.length === 0) return null;
  return (
    <Button
      type="button"
      size="lg"
      variant="outline"
      aria-pressed={speech.speaking}
      onClick={() => speech.toggle(lines)}
      className={cn("h-14 rounded-2xl px-6 text-base", className)}
      data-testid="listen-button"
    >
      {speech.speaking ? <Square aria-hidden data-icon="inline-start" /> : <Volume2 aria-hidden data-icon="inline-start" />}
      {speech.speaking ? t("listen.stop") : t("listen.start")}
    </Button>
  );
}
