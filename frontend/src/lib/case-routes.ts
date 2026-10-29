"use client";

import { useParams, usePathname, useSearchParams } from "next/navigation";
import { CASE_PLACEHOLDER, IS_APP } from "./case-paths";

export { CASE_PLACEHOLDER, IS_APP, caseHref, caseSection } from "./case-paths";

/** The id of the case being looked at, in either build. Empty only while the address is still being read. */
export function useCaseId(): string {
  const params = useParams<{ caseId?: string }>();
  const search = useSearchParams();
  if (IS_APP) return search.get("id") ?? "";
  return params.caseId ?? "";
}

/** The id of the case whose page is open right now (for highlighting it in the history), or "" on any other page. */
export function useCurrentCaseId(): string {
  const pathname = usePathname();
  const search = useSearchParams();
  const match = /^\/cases\/([^/]+)/.exec(pathname);
  if (!match || match[1] === "new") return "";
  if (IS_APP) return match[1] === CASE_PLACEHOLDER ? (search.get("id") ?? "") : "";
  return decodeURIComponent(match[1]);
}
