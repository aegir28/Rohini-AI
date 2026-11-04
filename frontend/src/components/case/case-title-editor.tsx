"use client";

import { useState } from "react";
import { Pencil } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import type { CaseSummary } from "@/domain/types";
import { api } from "@/lib/api";
import { cn } from "@/lib/utils";
import { MAX_TITLE_CHARS } from "@/lib/case-title";
import { caseTitle } from "./case-row";
import { t } from "@/i18n";

/**
 * The case's visible name with a small rename control. Only the name changes: the case id, link and everything
 * attached to the case stay as they are, and every screen reads the name from the case, so the new name shows
 * everywhere after the save.
 */
export function CaseTitleEditor({ c, className }: { c: Pick<CaseSummary, "id" | "title" | "concern">; className?: string }) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);

  const start = () => {
    setValue(caseTitle(c));
    setFailed(false);
    setEditing(true);
  };
  const save = async () => {
    if (!value.trim()) return;
    setBusy(true);
    setFailed(false);
    try {
      await api.renameCase(c.id, value);
      setEditing(false);
    } catch {
      setFailed(true);
    } finally {
      setBusy(false);
    }
  };

  if (!editing) {
    return (
      <div className="flex min-w-0 items-center gap-2">
        <h1 className={cn("truncate", className)}>{caseTitle(c)}</h1>
        <Button type="button" variant="ghost" size="icon" aria-label={t("case.rename")} onClick={start} className="no-print shrink-0">
          <Pencil aria-hidden className="size-4" />
        </Button>
      </div>
    );
  }
  return (
    <form
      className="no-print space-y-2"
      onSubmit={(e) => {
        e.preventDefault();
        void save();
      }}
    >
      <label className="block text-sm text-muted-foreground" htmlFor={`case-name-${c.id}`}>{t("case.name")}</label>
      <div className="flex flex-wrap items-center gap-2">
        <Input id={`case-name-${c.id}`} value={value} maxLength={MAX_TITLE_CHARS} autoFocus onChange={(e) => setValue(e.target.value)} className="max-w-md" />
        <Button type="submit" disabled={busy || !value.trim()}>{t("common.save")}</Button>
        <Button type="button" variant="ghost" disabled={busy} onClick={() => setEditing(false)}>{t("common.cancel")}</Button>
      </div>
      {failed && <p role="alert" className="text-sm text-urgent">{t("case.renameFailed")}</p>}
    </form>
  );
}
