"use client";

import { Suspense } from "react";
import { DoctorsScreen } from "@/v2/screens/doctors";

export default function Page() {
  return <Suspense><DoctorsScreen /></Suspense>;
}
