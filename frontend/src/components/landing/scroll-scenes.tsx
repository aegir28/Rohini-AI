"use client";

import Link from "next/link";
import { useEffect, useRef } from "react";
import { CTA_HREF, CTA_LABEL, SCENES } from "./content";

const clamp = (x: number, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const smooth = (a: number, b: number, x: number) => {
  const t = clamp((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
const BLEND = 0.05; // half-width of the soft blend between two scenes, in whole-page progress

/**
 * Three scenes, each a short film turned into frames that play as the page scrolls (down: forward, up: backward) with a slow
 * zoom-in. The last frame of one scene melts into the next (opacity and a soft blur); the text rises in and fades out; the
 * text moves a little slower than the picture. People who ask for reduced motion get still pictures and no script.
 */
export function ScrollScenes() {
  const wrap = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;
    const el = wrap.current;
    if (!el) return;
    let disposed = false;
    let cleanup = () => undefined as void;

    (async () => {
      const [{ default: gsap }, { ScrollTrigger }, { default: Lenis }] = await Promise.all([
        import("gsap"),
        import("gsap/ScrollTrigger"),
        import("lenis"),
      ]);
      if (disposed) return;
      gsap.registerPlugin(ScrollTrigger);
      const phone = window.matchMedia("(max-width: 767px)").matches;
      const dpr = Math.min(window.devicePixelRatio || 1, phone ? 1 : 1.5);

      const lenis = phone ? null : new Lenis({ lerp: 0.075, smoothWheel: true });
      lenis?.on("scroll", ScrollTrigger.update);
      const tick = (t: number) => lenis?.raf(t * 1000);
      if (lenis) gsap.ticker.add(tick);
      gsap.ticker.lagSmoothing(0);

      const scenes = SCENES.map((s, i) => {
        const root = el.querySelector<HTMLElement>(`[data-scene="${s.id}"]`)!;
        const canvas = root.querySelector("canvas")!;
        const text = root.querySelector<HTMLElement>("[data-text]")!;
        const count = phone ? s.frames.mobile : s.frames.desktop;
        const imgs: (HTMLImageElement | null)[] = Array(count).fill(null);
        return { i, root, canvas, ctx: canvas.getContext("2d")!, text, count, imgs, loaded: 0 };
      });
      const prefix = phone ? "m" : "d";
      const load = (sc: (typeof scenes)[number], n: number) =>
        new Promise<void>((res) => {
          const img = new Image();
          img.decoding = "async";
          img.onload = () => {
            sc.imgs[n] = img;
            sc.loaded++;
            res();
          };
          img.onerror = () => res();
          img.src = `/landing/${SCENES[sc.i].id}/${prefix}-${String(n + 1).padStart(2, "0")}.webp`;
        });
      // the first scene first, the others while the person reads
      (async () => {
        for (const sc of scenes) {
          const order = [0, ...Array.from({ length: sc.count - 1 }, (_, k) => k + 1)];
          for (let k = 0; k < order.length && !disposed; k += 4) await Promise.all(order.slice(k, k + 4).map((n) => load(sc, n)));
        }
      })();

      const size = () => {
        const w = window.innerWidth;
        const h = window.innerHeight;
        for (const sc of scenes) {
          sc.canvas.width = Math.round(w * dpr);
          sc.canvas.height = Math.round(h * dpr);
        }
      };
      size();
      window.addEventListener("resize", size);

      const draw = (sc: (typeof scenes)[number], p: number) => {
        const { ctx, canvas, imgs, count } = sc;
        const f = clamp(p) * (count - 1);
        const a = Math.floor(f);
        const frac = f - a;
        const near = (n: number) => {
          for (let d = 0; d < count; d++) {
            const im = imgs[n - d] ?? imgs[n + d];
            if (im) return im;
          }
          return null;
        };
        const im0 = near(a);
        if (!im0) return;
        const im1 = near(Math.min(a + 1, count - 1));
        const cover = (im: HTMLImageElement) => {
          const s = Math.max(canvas.width / im.width, canvas.height / im.height);
          const w = im.width * s;
          const h = im.height * s;
          ctx.drawImage(im, (canvas.width - w) / 2, (canvas.height - h) / 2, w, h);
        };
        ctx.globalAlpha = 1;
        cover(im0);
        if (im1 && frac > 0.02 && im1 !== im0) {
          ctx.globalAlpha = frac; // blend the next frame in: smooth at a low frame rate
          cover(im1);
          ctx.globalAlpha = 1;
        }
      };

      let target = 0;
      let shown = -1;
      let drawn = -1;
      const st = ScrollTrigger.create({
        trigger: el,
        start: "top top",
        end: "bottom bottom",
        onUpdate: (self) => (target = self.progress),
      });
      const intro = { v: 0 };
      gsap.to(intro, { v: 1, duration: 1.6, ease: "power2.out", delay: 0.2 });

      const frame = () => {
        shown = shown < 0 ? target : shown + (target - shown) * (phone ? 0.2 : 0.12);
        if (Math.abs(target - shown) < 0.00005) shown = target;
        const P = shown;
        const n = scenes.length;
        for (const sc of scenes) {
          const lo = sc.i / n;
          const local = clamp((P - lo) * n);
          const fadeIn = sc.i === 0 ? 1 : smooth(lo - BLEND, lo + BLEND, P);
          const fadeOut = sc.i === n - 1 ? 0 : smooth(lo + 1 / n - BLEND, lo + 1 / n + BLEND, P);
          const op = fadeIn * (1 - fadeOut);
          sc.root.style.opacity = String(op);
          sc.root.style.visibility = op < 0.01 ? "hidden" : "visible";
          const zoom = 1 + 0.16 * local;
          sc.canvas.style.transform = `scale(${zoom.toFixed(4)})`;
          sc.canvas.style.filter = !phone && fadeOut > 0.01 ? `blur(${(fadeOut * 14).toFixed(1)}px)` : "";
          if (op > 0.01 && (Math.abs(drawn - P) > 0.0002 || sc.loaded < sc.count)) draw(sc, local);
          // text: rises in, fades out, and drifts a little slower than the picture
          const tin = sc.i === 0 ? intro.v : smooth(0.1, 0.3, local);
          const tout = sc.i === n - 1 ? smooth(0.82, 0.97, local) : smooth(0.72, 0.9, local);
          const t = tin * (1 - tout);
          const rise = (1 - tin) * 36 - tout * 28 - (phone ? 0 : local * 36);
          sc.text.style.opacity = t.toFixed(3);
          sc.text.style.transform = `translate3d(0, ${rise.toFixed(1)}px, 0)`;
          sc.text.style.pointerEvents = t > 0.4 ? "auto" : "none";
        }
        drawn = P;
      };
      gsap.ticker.add(frame);

      cleanup = () => {
        window.removeEventListener("resize", size);
        gsap.ticker.remove(frame);
        if (lenis) {
          gsap.ticker.remove(tick);
          lenis.destroy();
        }
        st.kill();
      };
    })();

    return () => {
      disposed = true;
      cleanup();
    };
  }, []);

  return (
    <>
      <div ref={wrap} className="motion-only relative h-[620vh] md:h-[720vh]">
        <div className="sticky top-0 h-[100svh] w-full overflow-hidden bg-[#14171c]">
          {SCENES.map((s, i) => (
            <div key={s.id} data-scene={s.id} className="absolute inset-0" style={{ opacity: i === 0 ? 1 : 0, visibility: i === 0 ? "visible" : "hidden" }}>
              {/* the still shows at once while the frames load */}
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img src={s.still} alt="" aria-hidden fetchPriority={i === 0 ? "high" : "low"} className="absolute inset-0 h-full w-full object-cover" />
              <canvas aria-hidden className="absolute inset-0 h-full w-full will-change-transform" />
              <div className="absolute inset-0 bg-gradient-to-b from-[#14171c]/55 via-[#14171c]/25 to-[#14171c]/70" />
              <div className="absolute inset-0 flex items-center justify-center px-6">
                <div data-text className="max-w-4xl text-center will-change-transform" style={{ opacity: 0 }}>
                  {i === 0 ? (
                    <h1 className="font-heading text-[2.1rem] font-light leading-[1.12] tracking-tight text-[#eceff3] sm:text-6xl md:text-7xl">{s.title}</h1>
                  ) : (
                    <h2 className="font-heading text-[1.8rem] font-light leading-[1.18] tracking-tight text-[#eceff3] sm:text-5xl md:text-6xl">{s.title}</h2>
                  )}
                  {s.cta && (
                    <Link href={CTA_HREF} className="landing-btn mt-9 inline-block px-8 py-3.5 text-base">
                      {CTA_LABEL}
                    </Link>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* Reduced motion: still pictures, no film, no script */}
      <div className="rm-only">
        {SCENES.map((s, i) => (
          <section key={s.id} className="relative flex min-h-[100svh] items-center justify-center overflow-hidden px-6 py-24">
            {/* eslint-disable-next-line @next/next/no-img-element */}
            <img src={s.still} alt="" aria-hidden loading={i === 0 ? "eager" : "lazy"} className="absolute inset-0 h-full w-full object-cover" />
            <div className="absolute inset-0 bg-[#14171c]/55" />
            <div className="relative max-w-4xl text-center">
              {i === 0 ? (
                <h1 className="font-heading text-4xl font-light leading-tight text-[#eceff3] sm:text-6xl">{s.title}</h1>
              ) : (
                <h2 className="font-heading text-3xl font-light leading-tight text-[#eceff3] sm:text-5xl">{s.title}</h2>
              )}
              {s.cta && (
                <Link href={CTA_HREF} className="landing-btn mt-9 inline-block px-8 py-3.5 text-base">
                  {CTA_LABEL}
                </Link>
              )}
            </div>
          </section>
        ))}
      </div>
    </>
  );
}
