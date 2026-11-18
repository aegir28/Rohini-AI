"use client";

import { useMemo } from "react";
import { qrModules, qrSvgPath } from "@/lib/qr";

/** The clinic's patient link as a QR code: black on white with its quiet zone, whatever the app's theme. */
export function ClinicQr({ link, label, className }: { link: string; label: string; className?: string }) {
  const symbol = useMemo(() => {
    try {
      return qrSvgPath(qrModules(link));
    } catch {
      return null; // a link too long to encode: the link itself is still shown in full
    }
  }, [link]);
  if (!symbol) return null;
  return (
    <svg
      viewBox={`0 0 ${symbol.size} ${symbol.size}`}
      role="img"
      aria-label={label}
      shapeRendering="crispEdges"
      className={className}
      data-testid="clinic-qr"
    >
      <rect width={symbol.size} height={symbol.size} fill="#ffffff" />
      <path d={symbol.path} fill="#000000" />
    </svg>
  );
}

const escapeHtml = (s: string) =>
  s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&#39;");

/** Opens a plain, print-ready sign (the clinic's name, the QR code, and the link in writing) in its own window, so
 * the app's own screen never has to be laid out for paper. */
export function printClinicSign(input: { clinic: string; line: string; link: string; code: string }): void {
  let symbol: { path: string; size: number };
  try {
    symbol = qrSvgPath(qrModules(input.link));
  } catch {
    return;
  }
  const w = window.open("", "_blank", "width=720,height=900");
  if (!w) return;
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${symbol.size} ${symbol.size}" width="420" height="420" shape-rendering="crispEdges"><rect width="${symbol.size}" height="${symbol.size}" fill="#fff"/><path d="${symbol.path}" fill="#000"/></svg>`;
  w.document.write(
    `<!doctype html><html><head><meta charset="utf-8"><title>${escapeHtml(input.clinic)}</title><style>
      body{font-family:system-ui,sans-serif;text-align:center;margin:48px 24px;color:#0e2523}
      h1{font-size:34px;margin:0 0 8px}p{font-size:22px;margin:8px 0}.code{font-family:monospace;font-size:44px;font-weight:700;letter-spacing:8px;margin-top:20px}
    </style></head><body><h1>${escapeHtml(input.clinic)}</h1><p>${escapeHtml(input.line)}</p>${svg}<p class="code">${escapeHtml(input.code)}</p></body></html>`,
  );
  w.document.close();
  w.focus();
  w.print();
}
