"use client";

import { Gate, Redirect } from "@/v2/ui/gate";

/** Signed-in visitors land on the new-case chat; everyone else is sent to sign in (or the step they still owe). */
export default function Home() {
  return (
    <Gate page="app">
      <Redirect to="/new" />
    </Gate>
  );
}
