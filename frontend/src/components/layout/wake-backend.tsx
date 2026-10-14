"use client";

import { useEffect } from "react";
import { wakeBackend } from "@/lib/api/http/wake";

/** Renders nothing; asks the (possibly sleeping) backend to start as soon as the page opens. */
export function WakeBackend() {
  useEffect(() => wakeBackend(), []);
  return null;
}
