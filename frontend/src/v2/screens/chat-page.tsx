"use client";

import { useAccount } from "../state/account";
import { Analysis } from "./analysis";
import { NewCaseChat } from "./chat";

/** Keyed by the active profile, so switching profiles always starts from that person's own empty chat. */
export function NewCaseChatPage() {
  const { active } = useAccount();
  if (!active) return null;
  return <NewCaseChat key={active.id} />;
}

export function AnalysisPage() {
  const { active } = useAccount();
  if (!active) return null;
  return <Analysis key={active.id} />;
}
