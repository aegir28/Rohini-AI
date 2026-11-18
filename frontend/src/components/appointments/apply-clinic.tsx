"use client";

import { useState } from "react";
import { Check, Hourglass } from "lucide-react";
import { Button } from "@/components/ui/button";
import { LoadingState } from "@/components/medical/states";
import type { ClinicApplicationInput } from "@/domain/appointments";
import { useMyClinicApplication } from "@/features/appointments/hooks";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { ApiError, api } from "@/lib/api";

const KINDS = ["clinic", "doctor", "hospital", "lab"] as const;
const PHONE = /^\+?[0-9][0-9 -]{6,19}$/;
const field = "block h-11 w-full rounded-xl border bg-card px-3 text-base";

/**
 * How a clinic, hospital, lab or doctor asks to join. Nothing is listed or created by this form: a person checks the
 * application by phone first. The screen then shows where the application stands.
 */
export function ApplyClinic() {
  const lang = useUiLang();
  const existing = useMyClinicApplication();
  const [form, setForm] = useState<ClinicApplicationInput>({ label: "", kind: "clinic", city: "", phone: "", registrationNo: "" });
  const [again, setAgain] = useState(false);
  const [state, setState] = useState<"idle" | "sending" | "error" | "conflict">("idle");

  if (existing.status === "loading" && existing.data === undefined) return <LoadingState rows={2} />;
  const app = existing.data;
  if (app && !again) {
    return (
      <div className="space-y-4" data-testid="apply-status">
        <div className="surface flex items-start gap-3 p-5" role="status">
          {app.status === "pending" ? <Hourglass aria-hidden className="mt-0.5 size-6 shrink-0" /> : <Check aria-hidden className="mt-0.5 size-6 shrink-0 text-ok" />}
          <p>{tap(`apply.${app.status}`, { label: app.label }, lang)}</p>
        </div>
        {app.status === "rejected" && <Button variant="outline" onClick={() => setAgain(true)}>{tap("apply.again", {}, lang)}</Button>}
      </div>
    );
  }

  const valid = form.label.trim().length >= 2 && form.city.trim().length >= 1 && PHONE.test(form.phone.trim());
  const submit = async () => {
    setState("sending");
    try {
      await api.applyToRegisterClinic({ ...form, label: form.label.trim(), city: form.city.trim(), phone: form.phone.trim() });
      setState("idle");
      setAgain(false);
    } catch (e) {
      setState(e instanceof ApiError && e.status === 409 ? "conflict" : "error");
    }
  };

  return (
    <form
      className="max-w-lg space-y-4"
      data-testid="apply-form"
      onSubmit={(e) => {
        e.preventDefault();
        if (valid) void submit();
      }}
    >
      <p className="text-muted-foreground">{tap("apply.intro", {}, lang)}</p>
      <div className="space-y-1">
        <label htmlFor="apply-name" className="text-sm font-medium">{tap("apply.name", {}, lang)}</label>
        <input id="apply-name" value={form.label} maxLength={120} onChange={(e) => setForm({ ...form, label: e.target.value })} className={field} />
      </div>
      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">{tap("apply.kind", {}, lang)}</legend>
        <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
          {KINDS.map((k) => (
            <label key={k} className={`surface flex min-h-12 cursor-pointer items-center justify-center rounded-xl border px-3 text-base ${form.kind === k ? "border-primary ring-2 ring-primary/30" : ""}`}>
              <input type="radio" name="kind" value={k} checked={form.kind === k} onChange={() => setForm({ ...form, kind: k })} className="sr-only" />
              {tap(`apply.kind.${k}`, {}, lang)}
            </label>
          ))}
        </div>
      </fieldset>
      <div className="space-y-1">
        <label htmlFor="apply-city" className="text-sm font-medium">{tap("apply.city", {}, lang)}</label>
        <input id="apply-city" value={form.city} maxLength={80} onChange={(e) => setForm({ ...form, city: e.target.value })} className={field} />
      </div>
      <div className="space-y-1">
        <label htmlFor="apply-phone" className="text-sm font-medium">{tap("apply.phone", {}, lang)}</label>
        <input id="apply-phone" type="tel" inputMode="tel" value={form.phone} maxLength={20} onChange={(e) => setForm({ ...form, phone: e.target.value })} className={field} />
      </div>
      <div className="space-y-1">
        <label htmlFor="apply-reg" className="text-sm font-medium">{tap("apply.reg", {}, lang)}</label>
        <input id="apply-reg" value={form.registrationNo ?? ""} maxLength={60} onChange={(e) => setForm({ ...form, registrationNo: e.target.value })} className={field} />
        <p className="text-sm text-muted-foreground">{tap("apply.regHint", {}, lang)}</p>
      </div>
      <Button type="submit" size="lg" className="h-12 rounded-2xl" disabled={!valid || state === "sending"}>
        {state === "sending" ? tap("apply.sending", {}, lang) : tap("apply.submit", {}, lang)}
      </Button>
      {(state === "error" || state === "conflict") && (
        <p role="alert" className="text-sm text-destructive">{state === "conflict" ? tap("apply.conflict", {}, lang) : tap("apply.error", {}, lang)}</p>
      )}
    </form>
  );
}
