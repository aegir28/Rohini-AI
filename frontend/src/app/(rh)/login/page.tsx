"use client";

import { Redirect } from "@/v2/ui/gate";

/** The old sign-in address: Google is the only way in now. */
export default function Page() {
  return <Redirect to="/welcome" />;
}
