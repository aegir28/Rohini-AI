"use client";

import { useParams } from "next/navigation";
import { CaseConversation } from "@/components/chat/case-conversation";

/** A case opens as a conversation; the analysis, report, questions and second opinion are one tap away from it. */
export default function CaseConversationPage() {
  const { caseId } = useParams<{ caseId: string }>();
  return <CaseConversation caseId={caseId} />;
}
