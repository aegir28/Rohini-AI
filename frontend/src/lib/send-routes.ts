"use client";

import { useParams, useSearchParams } from "next/navigation";
import { IS_APP } from "./case-paths";

export { SEND_PLACEHOLDER, sendHref } from "./send-paths";

/** The clinic code being looked at, in either build. */
export function useSendCode(): string {
  const params = useParams<{ code?: string }>();
  const search = useSearchParams();
  if (IS_APP) return search.get("code") ?? "";
  return params.code ?? "";
}
