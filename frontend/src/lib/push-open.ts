/**
 * Where tapping an appointment or visit notification may take the app. The Android shell builds the path itself from a
 * well-formed id (MainActivity.visitNoticePath) and hands it to the page; the page accepts only these two shapes, so a
 * notification can never steer the app anywhere else. The screen behind the path still checks the booking is the
 * signed-in account's own (a patient) or the clinic's (a member).
 */
const UUID = "[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}";
const PATHS = [new RegExp(`^/appointments\\?booking=${UUID}$`), new RegExp(`^/clinic\\?request=${UUID}$`)];

export function safePushOpenPath(path: unknown): string | null {
  return typeof path === "string" && PATHS.some((r) => r.test(path)) ? path : null;
}
