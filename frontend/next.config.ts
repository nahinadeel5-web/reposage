import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // RepoSage uses client-side API calls and can be hosted as static files.
  output: "export",

  // cacheComponents and partialPrefetching are incompatible with static export
  // in Next.js 16, so they are intentionally disabled for this deployment.
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
