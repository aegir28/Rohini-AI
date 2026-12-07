"use client";
/* eslint-disable react/no-unescaped-entities */
import { AnimatePresence, motion } from "framer-motion";
import { ArrowLeft, FlaskConical, X } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect } from "react";
import type { Profile } from "../_lib/types";
import { useApp } from "../_lib/store";

/** Rohini's constellation "R" (same geometry as the production mark), recoloured for the royal palette. */
export function Mark({ size = 36 }: { size?: number }) {
  const dots: [number, number, number][] = [[42.4, 38.2, 13], [150.7, 38.2, 13], [109.7, 102.7, 13], [42.2, 127.4, 13], [157.6, 162, 13]];
  return (
    <svg viewBox="0 0 200 200" width={size} height={size} aria-hidden style={{ flex: "none" }}>
      <path d="M58.4,38.2H134.7M42.3,54.2V111.4M53.95,49.27L98.15,91.63M142.1,51.7L118.3,89.2M119.8,115.15L147.5,149.55" fill="none" stroke="var(--teal)" strokeWidth={5} strokeLinecap="round" />
      {dots.map(([cx, cy, r]) => (<circle key={cx + "" + cy} cx={cx} cy={cy} r={r} fill="var(--gold)" />))}
    </svg>
  );
}

export function Wordmark({ size = 22 }: { size?: number }) {
  return (
    <span className="row" style={{ gap: 8 }}>
      <Mark size={size + 12} />
      <span className="serif" style={{ fontSize: size, letterSpacing: ".02em" }}>Rohini <span className="gold">AI</span></span>
    </span>
  );
}

export function Avatar({ p, size }: { p: Pick<Profile, "name" | "hue">; size?: "sm" | "lg" | "xl" }) {
  return (
    <span className={`avatar ${size ?? ""}`} style={{ background: `linear-gradient(145deg, hsl(${p.hue} 55% 42%), hsl(${(p.hue + 40) % 360} 60% 28%))` }} aria-hidden>
      {p.name.trim()[0]?.toUpperCase()}
    </span>
  );
}

export function Btn({ kind = "ghost", block, small, children, className = "", ...rest }: { kind?: "gold" | "teal" | "ghost" | "quiet" | "danger"; block?: boolean; small?: boolean; children: ReactNode; className?: string } & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button {...rest} className={`btn ${kind} ${block ? "block" : ""} ${small ? "sm" : ""} ${className}`}>{children}</button>
  );
}

export const Chip = ({ tone, children }: { tone?: "gold" | "teal" | "danger" | "sim"; children: ReactNode }) => <span className={`chip ${tone ?? ""}`}>{children}</span>;

/** Marks anything that is not real. Every simulated behaviour carries one. */
export const SimTag = ({ children = "Simulated" }: { children?: ReactNode }) => (
  <span className="chip sim"><FlaskConical size={12} />{children}</span>
);

export function Toggle({ on, onChange, label }: { on: boolean; onChange: (v: boolean) => void; label: string }) {
  return <button role="switch" aria-checked={on} aria-label={label} className="toggle" onClick={() => onChange(!on)} />;
}

export function Sheet({ open, onClose, children, mid, label }: { open: boolean; onClose: () => void; children: ReactNode; mid?: boolean; label: string }) {
  useEffect(() => {
    if (!open) return;
    const k = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", k);
    return () => window.removeEventListener("keydown", k);
  }, [open, onClose]);
  return (
    <AnimatePresence>
      {open && (
        <motion.div className={`scrim ${mid ? "mid" : ""}`} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
          <motion.div role="dialog" aria-modal aria-label={label} className="sheet" initial={{ y: mid ? 20 : 80, opacity: 0, scale: mid ? 0.96 : 1 }} animate={{ y: 0, opacity: 1, scale: 1 }} exit={{ y: mid ? 10 : 60, opacity: 0 }} transition={{ type: "spring", damping: 28, stiffness: 320 }}>
            {!mid && <div className="grab" />}
            {children}
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

export function Header({ title, sub, back = true, right }: { title?: ReactNode; sub?: ReactNode; back?: boolean | string; right?: ReactNode }) {
  const { back: goBack, go } = useApp();
  return (
    <div className="topbar">
      {back && (
        <button className="ib" aria-label="Back" onClick={() => (typeof back === "string" ? go(back) : goBack())}><ArrowLeft size={22} /></button>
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

export function Modal({ open, onClose, title, children, actions }: { open: boolean; onClose: () => void; title: string; children: ReactNode; actions: ReactNode }) {
  return (
    <Sheet open={open} onClose={onClose} mid label={title}>
      <div className="row" style={{ alignItems: "flex-start" }}>
        <h2 className="h2 grow">{title}</h2>
        <button className="ib" aria-label="Close" onClick={onClose}><X size={20} /></button>
      </div>
      <div className="col" style={{ margin: "10px 0 18px" }}>{children}</div>
      <div className="row wrap" style={{ justifyContent: "flex-end" }}>{actions}</div>
    </Sheet>
  );
}

/** Animated line chart for a lab trend. */
export function Spark({ values, dates, flag }: { values: number[]; dates: string[]; flag: "high" | "low" | "ok" }) {
  const w = 280, h = 90, pad = 14;
  const min = Math.min(...values), max = Math.max(...values), span = max - min || 1;
  const pts = values.map((v, i) => [pad + (i * (w - pad * 2)) / (values.length - 1), h - pad - ((v - min) / span) * (h - pad * 2 - 12)] as const);
  const d = pts.map((p, i) => `${i ? "L" : "M"}${p[0]},${p[1]}`).join(" ");
  const col = flag === "ok" ? "var(--teal)" : "var(--gold)";
  return (
    <svg viewBox={`0 0 ${w} ${h + 16}`} width="100%" style={{ maxHeight: 130 }} role="img" aria-label={`Trend: ${values.join(", ")}`}>
      <motion.path d={d} fill="none" stroke={col} strokeWidth={2.5} strokeLinecap="round" strokeLinejoin="round" initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.1, ease: "easeOut" }} />
      {pts.map((p, i) => (
        <g key={i}>
          <motion.circle cx={p[0]} cy={p[1]} r={i === pts.length - 1 ? 5 : 3.5} fill={col} initial={{ scale: 0 }} animate={{ scale: 1 }} transition={{ delay: 0.25 + i * 0.2 }} />
          <text x={p[0]} y={p[1] - 9} textAnchor="middle" fontSize="10" fill="var(--muted)">{values[i]}</text>
          <text x={p[0]} y={h + 12} textAnchor="middle" fontSize="9" fill="var(--faint)">{dates[i]}</text>
        </g>
      ))}
    </svg>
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

export const fmtDate = (ts: number) => new Date(ts).toLocaleDateString("en-IN", { day: "numeric", month: "short", year: "numeric" });
export const fmtTime = (ts: number) => new Date(ts).toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" });
