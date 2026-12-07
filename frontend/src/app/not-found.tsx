import Link from "next/link";
import "@/v2/styles.css";

export default function NotFound() {
  return (
    <div className="rh">
      <main id="main" className="rhmain" style={{ alignItems: "center", justifyContent: "center", textAlign: "center", gap: 14, padding: 24 }}>
        <p className="eyebrow">404</p>
        <h1 className="h1">We couldn&apos;t find that page</h1>
        <p className="muted">It may have moved. You can start again from the beginning.</p>
        <Link href="/" className="btn gold">Back to start</Link>
      </main>
    </div>
  );
}
