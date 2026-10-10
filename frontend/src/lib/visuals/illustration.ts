/**
 * Which parts of the body the person's OWN records mention, by matching words in the report text. A mention is not a
 * finding: this never reads a scan, never says where anything was found, and never infers a side, organ position or
 * quadrant. No body outline or highlight is drawn from it, because a word cannot establish a location.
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
  /** The exact words in the report that mention this part of the body. */
  matched: string[];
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
    });
  }
  return out;
}
