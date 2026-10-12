import { FlaskConical } from "lucide-react";
import { BRAND } from "@/config/brand";
import { t } from "@/i18n";
import { isNonProductionDeploy } from "@/lib/environment";

/** Persistent on every screen: this is a demo on fictional data. */
export function SafetyBanner() {
  // A preview or branch deploy always says so, whatever BRAND.isDemo is: it runs on built-in sample data only.
  const preview = isNonProductionDeploy();
  if (!BRAND.isDemo && !preview) return null;
  return (
    <div
      role="region"
      aria-label="Demo notice"
      className="no-print sticky top-0 z-50 border-b border-border bg-card-raised px-3 py-1.5 text-center text-xs text-muted-foreground sm:text-[0.8rem]"
    >
      <FlaskConical aria-hidden className="mr-1.5 inline size-3.5 -translate-y-px" />
      <span className="hidden sm:inline">{preview ? "Preview build: built-in sample data only. Nothing here is saved to, or read from, the real service. Do not enter real information." : t("banner.demo")}</span>
      <span className="sm:hidden">{preview ? "Preview build: sample data only" : t("banner.short")}</span>
    </div>
  );
}
