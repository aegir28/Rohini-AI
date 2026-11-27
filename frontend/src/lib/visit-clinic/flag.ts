/**
 * The clinic dashboard of Visit Flow v2 uses the SAME single public flag as the patient screens:
 * NEXT_PUBLIC_VISIT_FLOW_ENABLED (default off; see lib/visit-flow.ts). Off keeps today's workspace exactly as it is.
 * On, the clinic screens use the Visit Flow v2 API, which answers 404 until the server flag
 * ADVISORAI_VISIT_FLOW_ENABLED is on and the migrations are applied: turn all of them on together.
 */
export { visitFlowEnabled } from "@/lib/visit-flow";
