"use client";

import { useParams } from "next/navigation";
import { SendCase } from "@/components/clinic/send-case";
import { PageHeader } from "@/components/layout/page-header";
import { useUiLang } from "@/features/family/language";
import { tcl } from "@/i18n/clinic-text";

/** /send/{code}: what a patient reaches from a clinic's link, to send it one of their own finished cases. */
export default function SendCasePage() {
  const { code } = useParams<{ code: string }>();
  const lang = useUiLang();
  return (
    <>
      <PageHeader title={tcl("send.pageTitle", {}, lang)} />
      <SendCase code={code} />
    </>
  );
}
