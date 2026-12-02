"use client";

import { Gate } from "@/v2/ui/gate";
import { Welcome } from "@/v2/screens/onboarding";

export default function Page() {
  return <Gate page="welcome"><Welcome /></Gate>;
}
