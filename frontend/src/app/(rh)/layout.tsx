import "@/v2/styles.css";

/** Every patient screen lives inside this frame: the royal clinical theme, scoped under `.rh`. */
export default function PatientLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="rh">
      <main id="main" className="rhmain">{children}</main>
    </div>
  );
}
