"use client";

import { Gate } from "@/v2/ui/gate";
import { Consent } from "@/v2/screens/onboarding";

export default function Page() {
  return <Gate page="consent"><Consent /></Gate>;
}
