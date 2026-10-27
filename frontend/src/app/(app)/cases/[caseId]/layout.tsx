import { CASE_PLACEHOLDER } from "@/lib/case-paths";
import { CaseLayoutClient } from "./case-layout-client";

/**
 * The website renders any case id on request. The phone app is a static export, so it builds each case page once under
 * the placeholder and reads the real id from the address (see src/lib/case-routes.ts). The website still renders any id
 * on request, because it is not exported.
 */
export function generateStaticParams() {
  return [{ caseId: CASE_PLACEHOLDER }];
}

export default function CaseLayout({ children }: { children: React.ReactNode }) {
  return <CaseLayoutClient>{children}</CaseLayoutClient>;
}
