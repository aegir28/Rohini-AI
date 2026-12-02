"use client";

import { Suspense } from "react";
import { Gate } from "@/v2/ui/gate";
import { ProfileForm } from "@/v2/screens/profiles";

export default function Page() {
  return <Gate page="profiles"><Suspense><ProfileForm /></Suspense></Gate>;
}
