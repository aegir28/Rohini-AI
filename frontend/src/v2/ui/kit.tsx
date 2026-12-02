"use client";

import { AnimatePresence, m as motion } from "framer-motion";
import { ArrowLeft, X } from "lucide-react";
import { useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useId, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import type { Profile } from "../lib/schemas";

/** For the few elements that use the `layout` prop: wrap them in <LazyMotion features={loadMotionMax}>. Loaded on demand. */
export const loadMotionMax = () => import("./motion-features-max").then((r) => r.default);

/** Rohini's constellation "R", in the royal palette (teal lines, gold stars). */
export function Mark({ size = 36 }: { size?: number }) {
  const dots: [number, number, number][] = [[42.4, 38.2, 13], [150.7, 38.2, 13], [109.7, 102.7, 13], [42.2, 127.4, 13], [157.6, 162, 13]];
  return (
    <svg viewBox="0 0 200 200" width={size} height={size} aria-hidden style={{ flex: "none" }} data-logo="mark">
      <path d="M58.4,38.2H134.7M42.3,54.2V111.4M53.95,49.27L98.15,91.63M142.1,51.7L118.3,89.2M119.8,115.15L147.5,149.55" fill="none" stroke="var(--teal)" strokeWidth={5} strokeLinecap="round" />
      {dots.map(([cx, cy, r]) => (
        <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} fill="var(--gold)" />
      ))}
    </svg>
  );
}

export function Wordmark({ size = 22 }: { size?: number }) {
  return (
    <span className="row" style={{ gap: 8 }}>
      <Mark size={size + 12} />
      <span className="serif" style={{ fontSize: size, letterSpacing: ".02em" }}>
        Rohini <span className="gold">AI</span>
      </span>
    </span>
  );
}

export function Avatar({ p, size }: { p: Pick<Profile, "name" | "hue">; size?: "sm" | "lg" | "xl" }) {
  return (
    <span className={`avatar ${size ?? ""}`} style={{ background: `linear-gradient(145deg, hsl(${p.hue} 55% 36%), hsl(${(p.hue + 40) % 360} 60% 24%))` }} aria-hidden>
      {p.name.trim()[0]?.toUpperCase()}
    </span>
  );
}

type BtnKind = "gold" | "teal" | "ghost" | "quiet" | "danger";
export function Btn({ kind = "ghost", block, small, children, className = "", type = "button", ...rest }: { kind?: BtnKind; block?: boolean; small?: boolean; children: ReactNode; className?: string } & ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button type={type} {...rest} className={`btn ${kind} ${block ? "block" : ""} ${small ? "sm" : ""} ${className}`}>
      {children}
    </button>
  );
}

export const Chip = ({ tone, children }: { tone?: "gold" | "teal" | "danger"; children: ReactNode }) => <span className={`chip ${tone ?? ""}`}>{children}</span>;

export function Toggle({ on, onChange, label }: { on: boolean; onChange: (v: boolean) => void; label: string }) {
  return <button type="button" role="switch" aria-checked={on} aria-label={label} className="toggle" onClick={() => onChange(!on)} />;
}

/** A bottom sheet (or centred dialog with `mid`). Closes on Escape and outside tap; focus moves in and is restored on close. */
export function Sheet({ open, onClose, children, mid, label }: { open: boolean; onClose: () => void; children: ReactNode; mid?: boolean; label: string }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const prev = document.activeElement as HTMLElement | null;
    const k = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "Tab" && ref.current) {
        const f = Array.from(ref.current.querySelectorAll<HTMLElement>('button:not(:disabled), a[href], input:not(:disabled), textarea:not(:disabled), select:not(:disabled), [tabindex]:not([tabindex="-1"])'));
        if (!f.length) return;
        const first = f[0], last = f[f.length - 1];
        if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
        else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
      }
    };
    window.addEventListener("keydown", k);
    const t = setTimeout(() => ref.current?.focus(), 30);
    return () => {
      window.removeEventListener("keydown", k);
      clearTimeout(t);
      prev?.focus?.();
    };
  }, [open, onClose]);
  return (
    <AnimatePresence>
      {open && (
        <motion.div className={`scrim ${mid ? "mid" : ""}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
          <motion.div ref={ref} tabIndex={-1} role="dialog" aria-modal="true" aria-label={label} className="sheet" initial={{ y: mid ? 20 : 80, opacity: 0, scale: mid ? 0.96 : 1 }} animate={{ y: 0, opacity: 1, scale: 1 }} exit={{ y: mid ? 10 : 60, opacity: 0 }} transition={{ type: "spring", damping: 28, stiffness: 320 }}>
            {!mid && <div className="grab" />}
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function Modal({ open, onClose, title, children, actions }: { open: boolean; onClose: () => void; title: string; children: ReactNode; actions: ReactNode }) {
  return (
    <Sheet open={open} onClose={onClose} mid label={title}>
      <div className="row" style={{ alignItems: "flex-start" }}>
        <h2 className="h2 grow">{title}</h2>
        <button type="button" className="ib" aria-label="Close" onClick={onClose}>
          <X size={20} />
        </button>
      </div>
      <div className="col" style={{ margin: "10px 0 18px" }}>
        {children}
      </div>
      <div className="row wrap" style={{ justifyContent: "flex-end" }}>
        {actions}
      </div>
    </Sheet>
  );
}

export function Header({ title, sub, back = true, right }: { title?: ReactNode; sub?: ReactNode; back?: boolean | string; right?: ReactNode }) {
  const router = useRouter();
  return (
    <div className="topbar">
      {back && (
        <button type="button" className="ib" aria-label="Back" onClick={() => (typeof back === "string" ? router.push(back) : window.history.length > 1 ? router.back() : router.push("/new"))}>
          <ArrowLeft size={22} />
        </button>
      )}
      <div className="grow">
        {title && <h1 className="h3 clamp2" style={{ fontSize: "1.1rem" }}>{title}</h1>}
        {sub && <div className="xs muted">{sub}</div>}
      </div>
      {right}
    </div>
  );
}

export function PageTitle({ eyebrow, title, sub }: { eyebrow?: string; title: ReactNode; sub?: ReactNode }) {
  return (
    <div className="col" style={{ gap: 8, margin: "6px 0 18px" }}>
      {eyebrow && <div className="eyebrow">{eyebrow}</div>}
      <h1 className="h1">{title}</h1>
      {sub && <p className="muted">{sub}</p>}
    </div>
  );
}

export function Empty({ icon, title, body, action }: { icon: ReactNode; title: string; body: string; action?: ReactNode }) {
  return (
    <div className="card flat center col" style={{ alignItems: "center", padding: 32, borderStyle: "dashed", boxShadow: "none" }}>
      <div className="teal">{icon}</div>
      <h3 className="h3">{title}</h3>
      <p className="muted sm" style={{ maxWidth: 380 }}>{body}</p>
      {action}
    </div>
  );
}

export const fmtDate = (iso: string) => new Date(iso).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
export const fmtTime = (iso: string) => new Date(iso).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
export const firstName = (name: string) => name.trim().split(/\s+/)[0] ?? name;

/** A brief status message (polite live region). */
const ToastCtx = createContext<(text: string) => void>(() => {});
export const useToast = () => useContext(ToastCtx);
export function ToastProvider({ children }: { children: ReactNode }) {
  const [t, setT] = useState<{ id: number; text: string } | null>(null);
  const id = useId();
  const show = useCallback((text: string) => {
    const n = Date.now();
    setT({ id: n, text });
    setTimeout(() => setT((c) => (c?.id === n ? null : c)), 3200);
  }, []);
  return (
    <ToastCtx.Provider value={show}>
      {children}
      <div id={id} className="toast-region" role="status" aria-live="polite">
        {t && <div className="toast">{t.text}</div>}
      </div>
    </ToastCtx.Provider>
  );
}
