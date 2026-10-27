"use client";

import { CaseConversation } from "@/components/chat/case-conversation";
import { useCaseId } from "@/lib/case-routes";

/** A case opens as a conversation; the analysis, report, questions and second opinion are one tap away from it. */
export default function CaseConversationPage() {
  const caseId = useCaseId();
  return <CaseConversation caseId={caseId} />;
}
