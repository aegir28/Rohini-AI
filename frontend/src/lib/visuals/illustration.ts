/**
 * Which educational illustration fits what the person's OWN records mention. It matches words that appear in the
 * report text; it never reads a scan and never says what a scan shows.
 */
export type BodyRegion = "abdomen" | "chest" | "head" | "knee" | "back";

const TERMS: Record<BodyRegion, RegExp> = {
  abdomen: /\b(abdomen|abdominal|belly|stomach|gallbladder|gall bladder|gallstones?|liver|bile|intestin\w*|bowel)\b/i,
  chest: /\b(chest|heart|cardiac|lungs?|breath\w*|ribs?)\b/i,
  head: /\b(head|headache|brain|migraine|skull)\b/i,
  knee: /\b(knee|acl|meniscus)\b/i,
  back: /\b(spine|spinal|back pain|sciatica|lumbar)\b/i,
};

export interface IllustrationChoice {
  region: BodyRegion;
  matched: string[];
  /** Only for the abdomen: the quadrant the record's words point to, if they say so. */
  quadrant?: "upper_right" | "upper_left" | "lower_right" | "lower_left";
}

function quadrantOf(text: string): IllustrationChoice["quadrant"] {
  const upper = /\bupper\b/i.test(text);
  const lower = /\blower\b/i.test(text);
  const right = /\bright\b/i.test(text) || /\b(gallbladder|gall bladder|gallstones?|liver)\b/i.test(text);
  const left = /\bleft\b/i.test(text);
  if (right && !left) return lower ? "lower_right" : upper || /\b(gallbladder|gall bladder|gallstones?|liver)\b/i.test(text) ? "upper_right" : undefined;
  if (left && !right) return lower ? "lower_left" : upper ? "upper_left" : undefined;
  return undefined;
}

export function chooseIllustrations(texts: readonly string[]): IllustrationChoice[] {
  const joined = texts.join(" ");
  const out: IllustrationChoice[] = [];
  for (const region of Object.keys(TERMS) as BodyRegion[]) {
    const matches = joined.match(new RegExp(TERMS[region].source, "gi"));
    if (!matches) continue;
    out.push({
      region,
      matched: [...new Set(matches.map((m) => m.toLowerCase()))],
      quadrant: region === "abdomen" ? quadrantOf(joined) : undefined,
    });
  }
  return out;
}
