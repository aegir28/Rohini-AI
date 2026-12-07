"use client";

import { FlaskConical, Phone, ShieldAlert } from "lucide-react";
import { effectiveApiMode } from "@/lib/environment";
import { DEMO_BANNER, SYNTHETIC_NOTICE } from "../lib/constants";
import { SELF_HARM_TEXT } from "../lib/urgent";
import { Btn } from "./kit";

/** In the in-browser demo only: the report on screen is written by hand and is not based on the person's files. Always visible. */
export function DemoBanner() {
  if (effectiveApiMode() !== "mock") return null;
  return (
    <div className="callout warn sm" role="note" data-testid="demo-banner" style={{ margin: "0 auto", maxWidth: 760, width: "100%" }}>
      <FlaskConical size={16} style={{ flex: "none", marginTop: 2 }} />
      <span>{DEMO_BANNER}</span>
    </div>
  );
}

/** Near the composer, in every mode, while the product accepts synthetic (fictional) information only. */
export function SyntheticNote() {
  return <div className="xs faint center" data-testid="synthetic-note" style={{ marginTop: 4 }}>{SYNTHETIC_NOTICE}</div>;
}

/** The emergency card: shown first, above everything else, with numbers that can be tapped. It never blocks help. */
export function UrgentCard({ text, selfHarm, onContinue, onClose }: { text: string; selfHarm: boolean; onContinue?: () => void; onClose: () => void }) {
  const lines = text.split(/\n\n/);
  return (
    <div className="callout danger" role="alert" data-testid="urgent-card" style={{ maxWidth: 760, margin: "0 auto 8px", flexDirection: "column", gap: 8 }}>
      <div className="row" style={{ gap: 8, fontWeight: 700 }}><ShieldAlert size={20} style={{ flex: "none" }} />This may be an emergency</div>
      {lines.map((l, i) => <p key={i} style={{ margin: 0 }}>{l}</p>)}
      {selfHarm && !text.includes("14416") && <p style={{ margin: 0 }}>{SELF_HARM_TEXT}</p>}
      <div className="row wrap" style={{ gap: 8 }}>
        <a className="btn gold" href="tel:112"><Phone size={14} /> Call 112</a>
        <a className="btn ghost" href="tel:108"><Phone size={14} /> Call 108</a>
        {selfHarm && <a className="btn ghost" href="tel:14416"><Phone size={14} /> Tele-MANAS 14416</a>}
      </div>
      <div className="row wrap" style={{ gap: 8 }}>
        {onContinue && <Btn kind="quiet" small style={{ whiteSpace: "normal", height: "auto", padding: "8px 14px" }} onClick={onContinue}>This is not happening now. Continue to my report</Btn>}
        <Btn kind="quiet" small onClick={onClose}>Edit my message</Btn>
      </div>
    </div>
  );
}
