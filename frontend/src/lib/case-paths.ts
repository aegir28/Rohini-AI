/**
 * Where a case lives in the address bar.
 *
 * The website puts the case id in the path (/cases/abc/report). The phone app is a set of files packed into the app
 * (NEXT_PUBLIC_TARGET=app, a static export): it cannot know every case id when it is built, so every case page is built
 * once under a placeholder and the real id travels in the address after the question mark
 * (/cases/_/report/?id=abc). Every link to a case page goes through `caseHref`, and every page reads the id with
 * `useCaseId` (src/lib/case-routes.ts), so the two builds behave the same and nothing else needs to know the difference.
 */
export const IS_APP = process.env.NEXT_PUBLIC_TARGET === "app";

/** The path segment the app build uses in place of the case id. */
export const CASE_PLACEHOLDER = "_";

/** The address of a case page. `path` is what follows the id: "", "/report", "/analysis/evidence", "/print?run=1". */
export function caseHref(caseId: string, path = "", app: boolean = IS_APP): string {
  if (!app) return `/cases/${caseId}${path}`;
  const [section, query] = splitQuery(path);
  const params = new URLSearchParams({ id: caseId });
  if (query) new URLSearchParams(query).forEach((value, key) => params.append(key, value));
  return `/cases/${CASE_PLACEHOLDER}${section}/?${params.toString()}`;
}

/** The part of a case address after the id ("" for the overview), whichever build made the address. */
export function caseSection(pathname: string, caseId: string, app: boolean = IS_APP): string {
  const prefix = app ? `/cases/${CASE_PLACEHOLDER}` : `/cases/${caseId}`;
  if (pathname !== prefix && !pathname.startsWith(`${prefix}/`)) return "";
  const rest = pathname.slice(prefix.length).replace(/\/+$/, "");
  return rest;
}

function splitQuery(path: string): [string, string] {
  const at = path.indexOf("?");
  return at === -1 ? [path, ""] : [path.slice(0, at), path.slice(at + 1)];
}
