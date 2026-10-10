import type { BodyRegion, IllustrationChoice } from "@/lib/visuals/illustration";

const LABEL: Record<BodyRegion, string> = {
  abdomen: "the belly (abdomen)",
  chest: "the chest and heart area",
  head: "the head",
  knee: "the knee",
  back: "the back and spine",
};

/**
 * Plain text, no picture. A body outline with a marked area would suggest where something was found, and a word in a
 * record cannot show that. So this only lists the parts of the body the records mention, with the words used.
 */
export function BodyIllustrations({ choices }: { choices: IllustrationChoice[] }) {
  if (!choices.length) return null;
  return (
    <div className="space-y-2" data-testid="body-illustration">
      <h3 className="font-heading text-lg">Parts of the body your records mention</h3>
      <ul className="list-inside list-disc space-y-1 text-sm">
        {choices.slice(0, 4).map((c) => (
          <li key={c.region}>
            {LABEL[c.region]}: your records use the words “{c.matched.slice(0, 3).join("”, “")}”.
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted-foreground">
        A mention is not a finding. This does not show where anything was found, and it is not your scan.
      </p>
    </div>
  );
}
