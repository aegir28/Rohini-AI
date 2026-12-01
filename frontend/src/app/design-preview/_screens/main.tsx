"use client";
/* eslint-disable react/no-unescaped-entities */
import { motion } from "framer-motion";
import { AlertTriangle, ChevronRight, FileText, FolderOpen, Loader2, Paperclip } from "lucide-react";
import { useApp } from "../_lib/store";
import type { Case } from "../_lib/types";
import { QUESTION_LIMIT } from "../_lib/data";
import { Btn, Chip, Empty, fmtDate } from "../_ui/kit";

export function CaseRow({ c }: { c: Case }) {
  const { go, s } = useApp();
  const left = QUESTION_LIMIT - (s.fu[c.id]?.asked ?? 0);
  return (
    <motion.button layout initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="card click flat row" onClick={() => go(c.status === "ready" ? `report/${c.id}` : `analysis/${c.id}`)}>
      <div style={{ width: 44, height: 44, borderRadius: 14, display: "grid", placeItems: "center", background: c.status === "failed" ? "var(--danger-soft)" : "var(--teal-soft)", flex: "none" }}>
        {c.status === "processing" ? <Loader2 className="spin teal" size={20} /> : c.status === "failed" ? <AlertTriangle size={20} style={{ color: "var(--danger)" }} /> : <FileText className="teal" size={20} />}
      </div>
      <div className="grow">
        <div className="h3" style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{c.title}</div>
        <div className="xs muted row wrap" style={{ gap: 8 }}>{fmtDate(c.createdAt)} · <Paperclip size={11} />{c.files.length}
          {c.status === "processing" && <Chip tone="gold">In progress</Chip>}{c.status === "failed" && <Chip tone="danger">Needs retry</Chip>}{c.status === "ready" && <Chip>{left} of {QUESTION_LIMIT} questions left</Chip>}</div>
      </div>
      <ChevronRight className="faint" size={18} />
    </motion.button>
  );
}

/** Past reports for the active profile only. */
export function CasesScreen() {
  const { profileCases, active, go } = useApp();
  return (
    <div className="scroll"><div className="page col">
      <p className="muted sm">Reports for <b>{active?.name}</b></p>
      {profileCases.length === 0 ? <Empty icon={<FolderOpen size={30} />} title="No reports yet" body="Tell Rohini what's happening and your report will appear here." action={<Btn kind="gold" onClick={() => go("chat")}>Start a case</Btn>} /> : profileCases.map((c) => <CaseRow key={c.id} c={c} />)}
    </div></div>
  );
}
