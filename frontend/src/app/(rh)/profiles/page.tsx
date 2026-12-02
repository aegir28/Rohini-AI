"use client";

import { Gate } from "@/v2/ui/gate";
import { ProfilePicker } from "@/v2/screens/profiles";

export default function Page() {
  return <Gate page="profiles"><ProfilePicker /></Gate>;
}
