"use client";

import Link from "next/link";
import "@/v2/styles.css";

/** Shown for any unexpected failure. It never shows technical detail, a stack, or the name of an internal part. */
export default function GlobalError({ reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <div className="rh">
      <main id="main" className="rhmain" style={{ alignItems: "center", justifyContent: "center", textAlign: "center", gap: 14, padding: 24 }}>
        <h1 className="h1">Something went wrong</h1>
        <p className="muted" role="alert">Nothing you entered was lost. Please try again.</p>
        <div className="row wrap" style={{ justifyContent: "center" }}>
          <button type="button" className="btn gold" onClick={reset}>Try again</button>
          <Link href="/" className="btn ghost">Back to start</Link>
        </div>
      </main>
    </div>
  );
}
