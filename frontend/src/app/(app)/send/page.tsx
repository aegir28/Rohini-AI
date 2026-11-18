"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/layout/page-header";
import { useUiLang } from "@/features/family/language";
import { tcl } from "@/i18n/clinic-text";
import { sendHref } from "@/lib/send-paths";

/** /send: a patient types the clinic code printed on the sign at reception, then continues to /send/{code}. */
export default function SendCodePage() {
  const lang = useUiLang();
  const router = useRouter();
  const [code, setCode] = useState("");
  const valid = /^[A-Z0-9]{4,24}$/.test(code);
  return (
    <>
      <PageHeader title={tcl("send.pageTitle", {}, lang)} description={tcl("send.codeIntro", {}, lang)} />
      <form
        className="max-w-sm space-y-3"
        onSubmit={(e) => {
          e.preventDefault();
          if (valid) router.push(sendHref(code));
        }}
      >
        <label htmlFor="clinic-code" className="text-sm font-medium">
          {tcl("clinic.codeLabel", {}, lang)}
        </label>
        <input
          id="clinic-code"
          value={code}
          maxLength={24}
          autoCapitalize="characters"
          autoComplete="off"
          onChange={(e) => setCode(e.target.value.toUpperCase().replace(/[^A-Z0-9]/g, ""))}
          className="block h-12 w-full rounded-xl border bg-card px-3 font-mono text-lg tracking-widest"
        />
        <Button type="submit" size="lg" disabled={!valid}>
          {tcl("send.codeGo", {}, lang)}
        </Button>
      </form>
    </>
  );
}
