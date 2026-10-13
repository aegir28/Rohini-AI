export const SCENES = [
  {
    id: "hero",
    frames: { desktop: 64, mobile: 32 },
    still: "/landing/hero/still.webp",
    title: "Before your second opinion — know exactly what to ask.",
    cta: true,
  },
  {
    id: "review",
    frames: { desktop: 64, mobile: 32 },
    still: "/landing/review/still.webp",
    title: "51 specialist doctors review your case. One senior doctor brings it all together.",
    cta: false,
  },
  {
    id: "orb",
    frames: { desktop: 64, mobile: 32 },
    still: "/landing/orb/still.webp",
    title: "A short, simple report: what was found, what it means, and what to ask.",
    cta: false,
  },
] as const;

export const CTA_LABEL = "Start your review";
export const CTA_HREF = "/signup";
