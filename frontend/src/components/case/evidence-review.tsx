"use client";

/* The source reference is authorized and may be a signed non-Next image URL. */
/* eslint-disable @next/next/no-img-element */
import { useMemo, useState } from "react";
import { Check, CircleAlert, EyeOff, X } from "lucide-react";
import type { PrescriptionEvidence } from "@/domain/types";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { cn } from "@/lib/utils";

type ReviewState = "unreviewed" | "confirmed" | "corrected" | "rejected";

const MARK_LABELS: Record<string, string> = {
  tick_check: "Tick or check",
  cross: "Cross",
  circle: "Circle",
  underline: "Underline",
  strike_through: "Strike-through",
  arrow: "Arrow",
  handwritten_correction: "Handwritten correction",
  checkbox: "Checkbox",
  unknown: "Unclassified mark",
};

function geometryStyle(geometry: PrescriptionEvidence["pages"][number]["annotations"][number]["geometry"], page: PrescriptionEvidence["pages"][number]) {
  const scale = page.coordinateSystem === "normalized_0_1" ? 1 : 1;
  return {
    left: `${geometry.x / scale * (page.coordinateSystem === "pixel" ? 100 / page.width : 100)}%`,
    top: `${geometry.y / scale * (page.coordinateSystem === "pixel" ? 100 / page.height : 100)}%`,
    width: `${geometry.width * (page.coordinateSystem === "pixel" ? 100 / page.width : 100)}%`,
    height: `${geometry.height * (page.coordinateSystem === "pixel" ? 100 / page.height : 100)}%`,
  };
}

function EvidencePage({ page, evidence }: { page: PrescriptionEvidence["pages"][number]; evidence: PrescriptionEvidence }) {
  const [review, setReview] = useState<Record<string, ReviewState>>({});
  const [selectedId, setSelectedId] = useState<string | null>(page.annotations[0]?.id ?? null);
  const selected = page.annotations.find((item) => item.id === selectedId) ?? null;
  const row = selected?.medicationRowId ? page.printedOcr.find((item) => item.id === selected.medicationRowId) : undefined;
  const reviewLabel = useMemo(() => selected ? review[selected.id] ?? "unreviewed" : "unreviewed", [review, selected]);

  return (
    <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem]">
      <div className="flex flex-col gap-3">
        <div className="relative overflow-hidden rounded-xl border bg-muted/20" style={{ aspectRatio: `${page.width} / ${page.height}` }}>
          <img src={page.sourceImageRef} alt={`Prescription page ${page.page}`} className="absolute inset-0 size-full object-contain" />
          {page.annotations.map((annotation) => (
            <button
              key={annotation.id}
              type="button"
              aria-label={`${MARK_LABELS[annotation.type] ?? annotation.type} annotation${annotation.uncertain ? ", uncertain" : ""}`}
              onClick={() => setSelectedId(annotation.id)}
              className={cn("absolute rounded-sm border-2 border-amber-500 bg-amber-400/20 focus-visible:outline-2 focus-visible:outline-ring", selectedId === annotation.id && "border-primary bg-primary/20")}
              style={geometryStyle(annotation.geometry, page)}
            />
          ))}
          {!page.annotations.length && <div className="absolute inset-0 grid place-items-center p-6 text-center text-sm text-muted-foreground">No visual marks were detected on this page.</div>}
        </div>
        <p className="text-xs text-muted-foreground">Page {page.page}. Source image is shown through the document reference returned by the authorized API. Original upload and OCR are unchanged.</p>
      </div>

      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap gap-2">
          <Badge variant="secondary">{evidence.generatedBy}</Badge>
          <Badge variant="outline">{evidence.detectorAvailable ? "Detector available" : "Detector unavailable"}</Badge>
        </div>
        {selected ? (
          <Card>
            <CardHeader>
              <CardTitle className="text-base">{MARK_LABELS[selected.type] ?? selected.type}</CardTitle>
              <CardDescription>{selected.uncertain ? "Visual observation only — interpretation is uncertain." : "Visual observation only — not a medication instruction."}</CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-3 text-sm">
              <div className="flex flex-wrap gap-2"><Badge variant="outline">{selected.associationState}</Badge><Badge variant="outline">Detector {evidence.generatedBy}</Badge></div>
              {row ? <div className="rounded-lg bg-muted/40 p-3"><p className="text-xs font-medium text-muted-foreground">Printed OCR evidence</p><p>{row.text}</p></div> : <p className="text-muted-foreground">No medication row is assigned. Proximity does not establish clinical meaning.</p>}
              <Alert><CircleAlert aria-hidden /><AlertTitle>Confirm before relying on this</AlertTitle><AlertDescription>A mark cannot establish that a medicine was started, stopped, taken, prescribed, or changed.</AlertDescription></Alert>
              <div className="grid grid-cols-3 gap-2">
                <Button size="sm" variant={reviewLabel === "confirmed" ? "default" : "outline"} onClick={() => setReview((prev) => ({ ...prev, [selected.id]: "confirmed" }))}><Check data-icon="inline-start" />Confirm</Button>
                <Button size="sm" variant={reviewLabel === "corrected" ? "default" : "outline"} onClick={() => setReview((prev) => ({ ...prev, [selected.id]: "corrected" }))}>Correct</Button>
                <Button size="sm" variant={reviewLabel === "rejected" ? "destructive" : "outline"} onClick={() => setReview((prev) => ({ ...prev, [selected.id]: "rejected" }))}><X data-icon="inline-start" />Reject</Button>
              </div>
              <p className="text-xs text-muted-foreground">Review choices are temporary in this version and are not saved or used to change the case.</p>
            </CardContent>
          </Card>
        ) : <p className="text-sm text-muted-foreground">Select an outlined observation to inspect it.</p>}
      </div>
    </div>
  );
}

export function EvidenceReview({ evidence }: { evidence?: PrescriptionEvidence }) {
  if (!evidence) return null;
  if (!evidence.pages.length) return <Alert><EyeOff aria-hidden /><AlertTitle>No evidence to review</AlertTitle><AlertDescription>The document remains available, but the detector did not return any reviewable pages.</AlertDescription></Alert>;
  return <Card><CardHeader><CardTitle>Prescription evidence review</CardTitle><CardDescription>Inspect observations against the original source. Visual marks never change medication instructions automatically.</CardDescription></CardHeader><CardContent className="flex flex-col gap-6">{evidence.pages.map((page) => <EvidencePage key={page.page} page={page} evidence={evidence} />)}</CardContent></Card>;
}
