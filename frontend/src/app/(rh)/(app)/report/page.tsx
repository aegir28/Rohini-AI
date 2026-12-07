"use client";

import { Suspense } from "react";
import { ReportScreen } from "@/v2/screens/report";

export default function Page() {
  return <Suspense><ReportScreen /></Suspense>;
}
