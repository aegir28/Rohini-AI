import type { BodyRegion, IllustrationChoice } from "@/lib/visuals/illustration";

const LABEL: Record<BodyRegion, string> = {
  abdomen: "the belly (abdomen)",
  chest: "the chest",
  head: "the head",
  knee: "the knee",
  back: "the back and spine",
};

const QUADRANT_TEXT = {
  upper_right: "the upper right part of the belly",
  upper_left: "the upper left part of the belly",
  lower_right: "the lower right part of the belly",
  lower_left: "the lower left part of the belly",
} as const;

/** A plain educational body outline. The tinted area marks a place WORDS in the person's records mention. */
function Figure({ choice }: { choice: IllustrationChoice }) {
  const q = choice.quadrant;
  return (
    <svg viewBox="0 0 160 232" role="img" aria-label={`Educational outline of ${LABEL[choice.region]}`} className="h-auto w-40 text-foreground">
      <circle cx={80} cy={22} r={16} fill="none" strokeWidth={2} className="stroke-current" />
      <path d="M58 44 H102 L112 120 H48 Z" fill="none" strokeWidth={2} className="stroke-current" />
      <path d="M58 46 L34 112 M102 46 L126 112" fill="none" strokeWidth={2} className="stroke-current" />
      <path d="M52 120 L56 206 M108 120 L104 206" fill="none" strokeWidth={2} className="stroke-current" />
      {choice.region === "head" && <circle cx={80} cy={22} r={16} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/20 stroke-current text-primary" />}
      {choice.region === "chest" && <rect x={62} y={48} width={36} height={30} rx={6} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/20 stroke-current text-primary" />}
      {choice.region === "abdomen" && (
        <g>
          <rect x={60} y={80} width={40} height={36} rx={6} fill="none" strokeWidth={1} className="stroke-current text-border" />
          <line x1={80} y1={80} x2={80} y2={116} strokeWidth={1} className="stroke-current text-border" />
          <line x1={60} y1={98} x2={100} y2={98} strokeWidth={1} className="stroke-current text-border" />
          {/* The figure faces the viewer, so the person's RIGHT side is on the left of the picture. */}
          {q === "upper_right" && <rect x={60} y={80} width={20} height={18} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/25 stroke-current text-primary" />}
          {q === "upper_left" && <rect x={80} y={80} width={20} height={18} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/25 stroke-current text-primary" />}
          {q === "lower_right" && <rect x={60} y={98} width={20} height={18} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/25 stroke-current text-primary" />}
          {q === "lower_left" && <rect x={80} y={98} width={20} height={18} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/25 stroke-current text-primary" />}
          {!q && <rect x={60} y={80} width={40} height={36} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/20 stroke-current text-primary" />}
        </g>
      )}
      {choice.region === "knee" && <circle cx={56} cy={162} r={9} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/20 stroke-current text-primary" />}
      {choice.region === "back" && <rect x={74} y={46} width={12} height={72} rx={5} strokeWidth={3} strokeDasharray="4 3" className="fill-primary/20 stroke-current text-primary" />}
      {/* Below the feet, clear of the outline. The figure faces the viewer, so the person's right is on the left. */}
      <text x={6} y={226} className="fill-current text-[11px] text-muted-foreground">Right side</text>
      <text x={154} y={226} textAnchor="end" className="fill-current text-[11px] text-muted-foreground">Left side</text>
    </svg>
  );
}

export function BodyIllustrations({ choices }: { choices: IllustrationChoice[] }) {
  if (!choices.length) return null;
  return (
    <div className="space-y-3" data-testid="body-illustration">
      <div className="flex flex-wrap gap-6">
        {choices.slice(0, 2).map((c) => (
          <figure key={c.region} className="space-y-1">
            <Figure choice={c} />
            <figcaption className="max-w-48 text-xs text-muted-foreground">
              Your records mention {c.quadrant ? QUADRANT_TEXT[c.quadrant] : LABEL[c.region]} ({c.matched.slice(0, 3).join(", ")}).
            </figcaption>
          </figure>
        ))}
      </div>
      <p className="text-xs text-muted-foreground">
        Educational illustration only. It is a general outline, not your scan, and it does not show where anything was found inside your body.
      </p>
    </div>
  );
}
