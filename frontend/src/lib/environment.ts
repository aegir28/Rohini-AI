/**
 * Which environment this build is, and which data path it may use.
 *
 * Netlify builds every pull-request preview and branch deploy with the SAME site variables as production (they are
 * set for context "all"), so without a guard a preview would sign real accounts up in, and write cases to, the
 * production Supabase project through the production backend. This module fails closed: a build whose context is
 * not "production" (or a local build) always uses the in-browser sample data and never the shared backend or auth,
 * whatever the public variables say. There is deliberately no flag to override this; a preview needs its own
 * isolated back end (not created here) before the rule can be relaxed in code review.
 */
export type DeployContext = "production" | "deploy-preview" | "branch-deploy" | "local" | (string & {});

export function deployContext(raw: string | undefined = process.env.NEXT_PUBLIC_DEPLOY_CONTEXT): DeployContext {
  return raw && raw.length > 0 ? raw : "local";
}

/** True only for the production deploy and local development builds, which talk to their own configured services. */
export function mayUseConfiguredServices(context: DeployContext = deployContext()): boolean {
  return context === "production" || context === "local";
}

export function isNonProductionDeploy(context: DeployContext = deployContext()): boolean {
  return !mayUseConfiguredServices(context);
}

/** The public variables, after the guard. A preview sees "mock" for both, whatever Netlify provides. */
export function effectiveApiMode(
  raw: string | undefined = process.env.NEXT_PUBLIC_API_MODE,
  context: DeployContext = deployContext(),
): "http" | "mock" {
  return raw === "http" && mayUseConfiguredServices(context) ? "http" : "mock";
}

export function effectiveAuthMode(
  raw: string | undefined = process.env.NEXT_PUBLIC_AUTH_MODE,
  context: DeployContext = deployContext(),
): "supabase" | "mock" {
  return raw === "supabase" && mayUseConfiguredServices(context) ? "supabase" : "mock";
}
