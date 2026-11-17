"use client";

import { NearbyCare } from "@/components/nearby/nearby-care";
import { PageHeader } from "@/components/layout/page-header";
import { useUiLang } from "@/features/family/language";
import { tn } from "@/i18n/nearby-text";

/** /nearby: tied-up hospitals, clinics and labs near the account, nearest first. A standalone screen reached
 * from the sidebar, so it never competes with the Home chat box. */
export default function NearbyPage() {
  const lang = useUiLang();
  return (
    <>
      <PageHeader title={tn("nearby.title", {}, lang)} description={tn("nearby.intro", {}, lang)} />
      <NearbyCare />
    </>
  );
}
