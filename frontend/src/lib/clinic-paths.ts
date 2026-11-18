import { IS_APP } from "./case-paths";

/** Placeholder segment the phone app's static export uses in place of the clinic and link ids (same idea as case pages). */
export const CLINIC_PLACEHOLDER = "_";

/** The address of one case in a clinic's inbox. The app carries the ids after the question mark. */
export function clinicCaseHref(partnerId: string, linkId: string, app: boolean = IS_APP): string {
  if (!app) return `/clinic/${partnerId}/${linkId}`;
  const params = new URLSearchParams({ partner: partnerId, link: linkId });
  return `/clinic/${CLINIC_PLACEHOLDER}/${CLINIC_PLACEHOLDER}/?${params.toString()}`;
}
