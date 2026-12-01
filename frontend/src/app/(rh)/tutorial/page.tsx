"use client";

import { Gate } from "@/v2/ui/gate";
import { Tutorial } from "@/v2/screens/onboarding";

export default function Page() {
  return <Gate page="tutorial"><Tutorial /></Gate>;
}
