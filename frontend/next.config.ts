import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Netlify sets CONTEXT (production | deploy-preview | branch-deploy | dev) while building. It is exposed so the app can
  // refuse to use the shared services from a preview (see src/lib/environment.ts). Unset -> "local".
  env: { NEXT_PUBLIC_DEPLOY_CONTEXT: process.env.CONTEXT ?? "local" },
};

export default nextConfig;
