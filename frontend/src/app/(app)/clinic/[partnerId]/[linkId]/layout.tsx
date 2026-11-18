import { CLINIC_PLACEHOLDER } from "@/lib/clinic-paths";

/** The phone app is a static export: this page is built once under a placeholder and the ids are read from the address. */
export function generateStaticParams() {
  return [{ partnerId: CLINIC_PLACEHOLDER, linkId: CLINIC_PLACEHOLDER }];
}

export default function ClinicCaseLayout({ children }: { children: React.ReactNode }) {
  return children;
}
