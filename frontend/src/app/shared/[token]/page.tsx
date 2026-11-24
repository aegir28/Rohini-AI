"use client";

import { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import { CircleAlert, ThumbsDown, ThumbsUp } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/textarea";
import { Dashboard } from "@/components/dashboard/dashboard";
import { DoctorFactsCard } from "@/components/report/doctor-facts-card";
import { Logo } from "@/components/layout/logo";
import { Skeleton } from "@/components/medical/states";
import type { SharedCase } from "@/domain/case-share";
import { ApiError, api } from "@/lib/api";
import { cn } from "@/lib/utils";

type Rating = "accurate" | "needs_correction" | "not_useful";
const RATINGS: { value: Rating; label: string }[] = [
  { value: "accurate", label: "Matches the records" },
  { value: "needs_correction", label: "Something needs correcting" },
  { value: "not_useful", label: "Not useful" },
];

/**
 * A no-login page: whoever holds this link can open it in any browser, with nothing to sign in to and nothing
 * installed. It shows exactly the report the person themselves sees, frozen at the review this link was made for,
 * and lets the doctor leave one anonymous rating. The link's owner never learns who opened it, only that someone did
 * and, if they chose to say, what they thought.
 */
export default function SharedCasePage() {
  const params = useParams<{ token: string }>();
  const token = params.token;
  const [state, setState] = useState<{ status: "loading" } | { status: "error" } | { status: "ok"; data: SharedCase }>({
    status: "loading",
  });

  useEffect(() => {
    let live = true;
    void (async () => {
      try {
        const data = await api.openSharedCase(token);
        if (live) setState({ status: "ok", data });
      } catch {
        if (live) setState({ status: "error" });
      }
    })();
    return () => {
      live = false;
    };
  }, [token]);

  return (
    <div className="min-h-dvh bg-background">
      <header className="border-b bg-card">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <Logo />
          <p className="hidden text-sm text-muted-foreground sm:block">Shared for a medical review</p>
        </div>
      </header>
      <main className="mx-auto max-w-3xl px-4 py-8 sm:px-6">
        {state.status === "loading" && (
          <div className="space-y-4" role="status" aria-busy="true">
            <span className="sr-only">Opening the report…</span>
            <Skeleton className="h-8 w-2/3" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-32 w-full" />
          </div>
        )}
        {state.status === "error" && (
          <div className="surface flex flex-col items-center gap-3 border-destructive/30 px-6 py-12 text-center" role="alert">
            <CircleAlert aria-hidden className="size-10 text-destructive" />
            <h1 className="text-xl">This link is no longer available</h1>
            <p className="max-w-md text-muted-foreground">
              It may have expired, been switched off, or reached how many times it can be opened. Please ask for a new one.
            </p>
          </div>
        )}
        {state.status === "ok" && (
          <div className="space-y-8">
            <DoctorFactsCard token={token} />
            <Dashboard report={state.data.caseReport} caseId="shared-case" viewerName="Doctor" />
            <FeedbackCard token={token} />
          </div>
        )}
      </main>
    </div>
  );
}

function FeedbackCard({ token }: { token: string }) {
  const [rating, setRating] = useState<Rating | null>(null);
  const [note, setNote] = useState("");
  const [sent, setSent] = useState(false);
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const submit = async (r: Rating) => {
    setRating(r);
    setSending(true);
    setProblem(null);
    try {
      await api.submitSharedCaseFeedback(token, { rating: r, note: note.trim() || undefined });
      setSent(true);
    } catch (e) {
      setProblem(e instanceof ApiError && e.status === 404 ? "This link is no longer available." : "We could not send that. Please try again.");
    } finally {
      setSending(false);
    }
  };

  if (sent) {
    return (
      <div className="surface flex items-center gap-3 border-l-[3px] border-l-ok p-5" role="status">
        <ThumbsUp aria-hidden className="size-6 shrink-0 text-ok" />
        <p>Thank you. Your note has been sent to the person who shared this.</p>
      </div>
    );
  }

  return (
    <div className="surface space-y-3 p-5" data-testid="doctor-feedback">
      <h2 className="font-heading text-lg text-ink">Was this useful to review before the visit?</h2>
      <Textarea
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="A note to go with your rating (optional) — add it before you tap a rating below"
        rows={2}
        maxLength={500}
        className={cn(sending && "opacity-60")}
        disabled={sending}
      />
      <div className="flex flex-wrap gap-2" role="group" aria-label="Rate this review">
        {RATINGS.map((r) => (
          <Button
            key={r.value}
            type="button"
            variant={rating === r.value ? "default" : "outline"}
            onClick={() => void submit(r.value)}
            disabled={sending}
          >
            {r.value === "not_useful" ? <ThumbsDown aria-hidden data-icon="inline-start" className="size-4" /> : null}
            {r.label}
          </Button>
        ))}
      </div>
      {problem && <p role="alert" className="text-sm text-destructive">{problem}</p>}
      <p className="text-xs text-muted-foreground">This is anonymous: no name or contact detail is collected.</p>
    </div>
  );
}
