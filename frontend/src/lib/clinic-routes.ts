"use client";

import { useParams, useSearchParams } from "next/navigation";
import { IS_APP } from "./case-paths";

/** The clinic and link ids of the inbox case being looked at, in either build. */
export function useClinicCaseIds(): { partnerId: string; linkId: string } {
  const params = useParams<{ partnerId?: string; linkId?: string }>();
  const search = useSearchParams();
  if (IS_APP) return { partnerId: search.get("partner") ?? "", linkId: search.get("link") ?? "" };
  return { partnerId: params.partnerId ?? "", linkId: params.linkId ?? "" };
}
