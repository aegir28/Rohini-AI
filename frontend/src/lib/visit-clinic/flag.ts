/**
 * The clinic dashboard of Visit Flow v2 is behind NEXT_PUBLIC_VISIT_FLOW (default off). Off keeps today's workspace
 * exactly as it is. On, the clinic screens use the Visit Flow v2 API, which answers 404 until the server flag
 * ADVISORAI_VISIT_FLOW_ENABLED is on and the migrations are applied: turn both on together. Read at call time so
 * tests can switch it.
 */
export const visitFlowEnabled = (raw: string | undefined = process.env.NEXT_PUBLIC_VISIT_FLOW): boolean => raw === "1";
